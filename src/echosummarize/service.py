"""Core orchestration for multi-mode summarization and grounded transcript Q&A."""

from __future__ import annotations

import re

from echosummarize.chunking import (
    build_citations_from_segments,
    chunk_transcript,
    format_timestamp,
    retrieve_relevant_chunks,
)
from echosummarize.config import Settings
from echosummarize.llm import TextGenerator, extract_json_object
from echosummarize.models import (
    AskResponse,
    ChapterItem,
    Citation,
    SummaryMode,
    SummaryPayload,
    TakeawayItem,
    TranscriptSegment,
)

TIMESTAMP_PARSE_RE = re.compile(r"^(?:(\d{1,2}):)?(\d{1,2}):(\d{2})$")


def _parse_timestamp_to_seconds(value: object, default: float = 0.0) -> float:
    if isinstance(value, (int, float)) and value >= 0:
        return float(value)
    if isinstance(value, str):
        match = TIMESTAMP_PARSE_RE.match(value.strip())
        if match:
            hours = int(match.group(1) or 0)
            minutes = int(match.group(2))
            seconds = int(match.group(3))
            return float(hours * 3600 + minutes * 60 + seconds)
    return max(0.0, default)


def _render_markdown(payload: SummaryPayload) -> str:
    if payload.mode == "brief":
        parts = ["## Executive Brief", "", payload.overview]
        if payload.bullets:
            parts.extend(["", "### Key Points"])
            parts.extend(f"- {bullet}" for bullet in payload.bullets)
        if payload.key_quote:
            parts.extend(["", f'> "{payload.key_quote}"'])
        return "\n".join(parts).strip()

    if payload.mode == "takeaways":
        parts = ["## Key Takeaways", "", payload.overview]
        if payload.takeaways:
            parts.append("")
            for idx, item in enumerate(payload.takeaways, start=1):
                parts.append(f"{idx}. **{item.title}** (`{item.timestamp}`) — {item.detail}")
        return "\n".join(parts).strip()

    parts = ["## Timestamped Chapters", "", payload.overview]
    if payload.chapters:
        parts.append("")
        for chapter in payload.chapters:
            parts.append(f"- **`{chapter.timestamp}` {chapter.title}** — {chapter.summary}")
    return "\n".join(parts).strip()


def _parse_summary_payload(mode: SummaryMode, raw_output: str) -> SummaryPayload:
    data = extract_json_object(raw_output) or {}
    fallback_text = raw_output.strip() or "No summary content returned."
    overview = str(data.get("overview") or "").strip()

    if mode == "brief":
        bullets = [str(b).strip() for b in data.get("bullets", []) if str(b).strip()]
        quote_raw = data.get("key_quote")
        key_quote = str(quote_raw).strip() if quote_raw else None
        payload = SummaryPayload(
            mode="brief",
            overview=overview or fallback_text,
            bullets=bullets,
            key_quote=key_quote,
            markdown="",
        )
        payload.markdown = _render_markdown(payload)
        return payload

    if mode == "takeaways":
        takeaways: list[TakeawayItem] = []
        for entry in data.get("takeaways", []):
            if not isinstance(entry, dict):
                continue
            title = str(entry.get("title") or "").strip()
            detail = str(entry.get("detail") or "").strip()
            if not title or not detail:
                continue
            secs = _parse_timestamp_to_seconds(
                entry.get("start_seconds", entry.get("timestamp", 0.0))
            )
            takeaways.append(
                TakeawayItem(
                    title=title,
                    detail=detail,
                    timestamp=format_timestamp(secs),
                    start_seconds=secs,
                )
            )
        payload = SummaryPayload(
            mode="takeaways",
            overview=overview or (fallback_text if not takeaways else "Key takeaways extracted."),
            takeaways=takeaways,
            markdown="",
        )
        payload.markdown = _render_markdown(payload)
        return payload

    chapters: list[ChapterItem] = []
    for entry in data.get("chapters", []):
        if not isinstance(entry, dict):
            continue
        title = str(entry.get("title") or "").strip()
        summary = str(entry.get("summary") or "").strip()
        if not title or not summary:
            continue
        secs = _parse_timestamp_to_seconds(
            entry.get("start_seconds", entry.get("timestamp", 0.0))
        )
        chapters.append(
            ChapterItem(
                title=title,
                start_seconds=secs,
                timestamp=format_timestamp(secs),
                summary=summary,
            )
        )
    payload = SummaryPayload(
        mode="chapters",
        overview=overview or (fallback_text if not chapters else "Timestamped chapter outline."),
        chapters=chapters,
        markdown="",
    )
    payload.markdown = _render_markdown(payload)
    return payload


def _build_summary_prompts(mode: SummaryMode, transcript_text: str) -> tuple[str, str]:
    system_prompt = (
        "You are an accurate technical editor summarizing a timestamped video transcript. "
        "Rely strictly on the transcript text. Do not invent facts or timestamps. "
        "Respond with valid JSON only, matching the requested schema."
    )
    if mode == "brief":
        schema = (
            '{"overview": "2-4 crisp sentences", '
            '"bullets": ["3-5 concise points"], '
            '"key_quote": "memorable exact or near-exact line from the transcript"}'
        )
    elif mode == "takeaways":
        schema = (
            '{"overview": "1-2 sentence framing", '
            '"takeaways": [{"title": "short headline", "detail": "1-2 sentences", '
            '"start_seconds": 0, "timestamp": "00:00"}]}'
        )
    else:
        schema = (
            '{"overview": "1-2 sentence framing", '
            '"chapters": [{"title": "chapter heading", "start_seconds": 0, '
            '"timestamp": "00:00", "summary": "1-2 sentences"}]}'
        )
    user_prompt = (
        f"Return a JSON object following this schema:\n{schema}\n\n"
        f"Timestamped transcript:\n{transcript_text}"
    )
    return system_prompt, user_prompt


def summarize_segments(
    segments: list[TranscriptSegment],
    mode: SummaryMode,
    llm: TextGenerator,
    settings: Settings,
) -> SummaryPayload:
    """Summarize timestamped segments into the requested structured mode."""
    chunks = chunk_transcript(
        segments,
        chunk_size=settings.transcript_chunk_size,
        chunk_overlap=settings.transcript_chunk_overlap,
    )
    if not chunks:
        raise ValueError("Transcript is empty after cleaning.")

    # Map stage for long transcripts exceeding a single chunk window.
    if len(chunks) == 1:
        combined_text = chunks[0].text[: settings.max_transcript_chars]
    else:
        partials: list[str] = []
        map_system = (
            "Distill this timestamped transcript chunk into concise bullet notes. "
            "Keep exact [MM:SS] timestamps for every notable point."
        )
        for chunk in chunks:
            partial = llm.invoke(map_system, chunk.text)
            partials.append(partial.strip())
        combined_text = "\n\n".join(partials)[: settings.max_transcript_chars]

    system_prompt, user_prompt = _build_summary_prompts(mode, combined_text)
    raw = llm.invoke(system_prompt, user_prompt)
    return _parse_summary_payload(mode, raw)


def answer_question(
    question: str,
    segments: list[TranscriptSegment],
    llm: TextGenerator,
    settings: Settings,
    top_k: int = 4,
) -> AskResponse:
    """Answer a question strictly grounded in retrieved timestamped transcript chunks."""
    chunks = chunk_transcript(
        segments,
        chunk_size=min(settings.transcript_chunk_size, 2400),
        chunk_overlap=min(settings.transcript_chunk_overlap, 300),
    )
    relevant_chunks = retrieve_relevant_chunks(question, chunks, top_k=top_k)
    context = "\n\n---\n\n".join(chunk.text for chunk in relevant_chunks)

    system_prompt = (
        "You answer questions strictly using the supplied timestamped transcript excerpts. "
        "Cite timestamps inline like [04:12]. If the excerpts do not answer the question, "
        "clearly say the transcript does not cover it. Return valid JSON: "
        '{"answer": "concise grounded answer", "grounded": true, '
        '"cited_timestamps": ["04:12"]}'
    )
    user_prompt = f"Question: {question}\n\nTranscript excerpts:\n{context}"
    raw = llm.invoke(system_prompt, user_prompt)
    parsed = extract_json_object(raw)

    base_citations = build_citations_from_segments(question, segments, top_k=3)
    if parsed and isinstance(parsed.get("answer"), str):
        answer_text = parsed["answer"].strip()
        grounded = bool(parsed.get("grounded", True))
        cited_labels = [
            str(ts).strip().strip("[]")
            for ts in parsed.get("cited_timestamps", [])
            if str(ts).strip()
        ]
        if cited_labels:
            citations: list[Citation] = []
            seen: set[str] = set()
            for label in cited_labels:
                secs = _parse_timestamp_to_seconds(label)
                norm = format_timestamp(secs)
                if norm in seen:
                    continue
                seen.add(norm)
                matching_excerpt = next(
                    (c.excerpt for c in base_citations if c.timestamp == norm),
                    None,
                )
                if matching_excerpt is None:
                    nearest = min(
                        segments,
                        key=lambda seg: abs(seg.start - secs),
                        default=None,
                    )
                    matching_excerpt = (
                        nearest.text.strip()[:220] if nearest else f"Referenced at {norm}"
                    )
                citations.append(
                    Citation(timestamp=norm, start_seconds=secs, excerpt=matching_excerpt)
                )
        else:
            citations = base_citations if grounded else []
    else:
        answer_text = raw.strip()
        grounded = bool(base_citations) and "does not cover" not in answer_text.lower()
        citations = base_citations if grounded else []

    return AskResponse(
        question=question,
        answer=answer_text,
        citations=citations,
        grounded=grounded,
        source="ollama",
        model=llm.model_name,
    )
