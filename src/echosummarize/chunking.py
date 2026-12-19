"""Timestamp formatting, transcript chunking, and lexical chunk retrieval."""

from __future__ import annotations

import math
import re
from collections import Counter

from langchain_text_splitters import RecursiveCharacterTextSplitter

from echosummarize.models import Citation, TranscriptChunk, TranscriptSegment

_WORD_RE = re.compile(r"[a-z0-9]{2,}")
_STOPWORDS = frozenset(
    {
        "a",
        "an",
        "and",
        "are",
        "as",
        "at",
        "be",
        "by",
        "did",
        "do",
        "does",
        "for",
        "from",
        "how",
        "in",
        "is",
        "it",
        "its",
        "of",
        "on",
        "or",
        "that",
        "the",
        "this",
        "to",
        "was",
        "we",
        "were",
        "what",
        "when",
        "where",
        "which",
        "who",
        "why",
        "with",
        "you",
        "your",
    }
)


def format_timestamp(seconds: float) -> str:
    """Format seconds into MM:SS or HH:MM:SS."""
    total = max(0, int(round(seconds)))
    hours, remainder = divmod(total, 3600)
    minutes, secs = divmod(remainder, 60)
    if hours > 0:
        return f"{hours}:{minutes:02d}:{secs:02d}"
    return f"{minutes:02d}:{secs:02d}"


def format_transcript_with_timestamps(segments: list[TranscriptSegment]) -> str:
    """Render transcript segments as newline-delimited `[MM:SS] text` lines."""
    return "\n".join(
        f"[{format_timestamp(seg.start)}] {seg.text.strip()}"
        for seg in segments
        if seg.text.strip()
    )


def chunk_transcript(
    segments: list[TranscriptSegment],
    chunk_size: int = 4000,
    chunk_overlap: int = 400,
) -> list[TranscriptChunk]:
    """Group timestamped transcript segments into overlapping chunks with exact ranges.

    If a single segment is longer than ``chunk_size``, it is split with LangChain's
    ``RecursiveCharacterTextSplitter`` while preserving the segment's timestamp span.
    """
    cleaned = [seg for seg in segments if seg.text.strip()]
    if not cleaned:
        return []

    effective_overlap = min(max(0, chunk_overlap), max(0, chunk_size - 1))
    chunks: list[TranscriptChunk] = []
    window: list[TranscriptSegment] = []
    window_len = 0

    def _emit(current_window: list[TranscriptSegment]) -> None:
        text = "\n".join(
            f"[{format_timestamp(seg.start)}] {seg.text.strip()}" for seg in current_window
        )
        start = current_window[0].start
        end = max(seg.end for seg in current_window)
        chunks.append(
            TranscriptChunk(
                chunk_id=len(chunks),
                start=start,
                end=end,
                timestamp_label=format_timestamp(start),
                text=text,
            )
        )

    splitter = RecursiveCharacterTextSplitter(
        chunk_size=chunk_size,
        chunk_overlap=effective_overlap,
        separators=["\n\n", "\n", ". ", " "],
    )

    for seg in cleaned:
        line = f"[{format_timestamp(seg.start)}] {seg.text.strip()}"
        if len(line) > chunk_size:
            if window:
                _emit(window)
                window = []
                window_len = 0
            for piece in splitter.split_text(seg.text.strip()):
                chunks.append(
                    TranscriptChunk(
                        chunk_id=len(chunks),
                        start=seg.start,
                        end=seg.end,
                        timestamp_label=format_timestamp(seg.start),
                        text=f"[{format_timestamp(seg.start)}] {piece}",
                    )
                )
            continue

        added = len(line) + (1 if window else 0)
        if window and window_len + added > chunk_size:
            _emit(window)
            # Carry trailing segments forward up to chunk_overlap characters.
            overlap_window: list[TranscriptSegment] = []
            overlap_len = 0
            for prev in reversed(window):
                prev_len = len(f"[{format_timestamp(prev.start)}] {prev.text.strip()}")
                if overlap_len + prev_len > effective_overlap:
                    break
                overlap_window.insert(0, prev)
                overlap_len += prev_len + 1
            window = overlap_window
            window_len = sum(
                len(f"[{format_timestamp(s.start)}] {s.text.strip()}") + 1 for s in window
            )

        window.append(seg)
        window_len += added

    if window:
        _emit(window)

    return chunks


def _tokenize(text: str) -> list[str]:
    return [tok for tok in _WORD_RE.findall(text.lower()) if tok not in _STOPWORDS]


def retrieve_relevant_chunks(
    question: str,
    chunks: list[TranscriptChunk],
    top_k: int = 4,
) -> list[TranscriptChunk]:
    """Rank transcript chunks against a question using TF-IDF cosine + phrase bonus."""
    if not chunks:
        return []
    q_tokens = _tokenize(question)
    if not q_tokens:
        return chunks[:top_k]

    doc_tokens = [_tokenize(c.text) for c in chunks]
    num_docs = len(chunks)
    df: Counter[str] = Counter()
    for tokens in doc_tokens:
        for tok in set(tokens):
            df[tok] += 1

    idf = {tok: math.log((1 + num_docs) / (1 + count)) + 1.0 for tok, count in df.items()}
    q_lower = question.lower().strip()
    scored: list[tuple[float, int, TranscriptChunk]] = []

    for idx, (chunk, tokens) in enumerate(zip(chunks, doc_tokens)):
        if not tokens:
            scored.append((0.0, -idx, chunk))
            continue
        tf = Counter(tokens)
        score = sum(
            (1.0 + math.log(tf[tok])) * idf.get(tok, 1.0)
            for tok in set(q_tokens)
            if tok in tf
        )
        # Small bonus for exact multi-word phrase matches.
        if len(q_tokens) >= 2 and q_lower in chunk.text.lower():
            score += 2.0
        # Normalize mildly by document length so huge chunks do not dominate.
        score /= math.sqrt(len(tokens) + 5.0)
        scored.append((score, -idx, chunk))

    scored.sort(key=lambda item: (item[0], item[1]), reverse=True)
    positive = [item[2] for item in scored if item[0] > 0.0][:top_k]
    if positive:
        return positive
    return chunks[: min(top_k, len(chunks))]


def build_citations_from_segments(
    question: str,
    segments: list[TranscriptSegment],
    top_k: int = 3,
) -> list[Citation]:
    """Select the most relevant individual transcript segments as timestamp citations."""
    if not segments:
        return []
    seg_chunks = [
        TranscriptChunk(
            chunk_id=i,
            start=seg.start,
            end=seg.end,
            timestamp_label=format_timestamp(seg.start),
            text=seg.text,
        )
        for i, seg in enumerate(segments)
        if seg.text.strip()
    ]
    top = retrieve_relevant_chunks(question, seg_chunks, top_k=top_k)
    citations: list[Citation] = []
    seen_timestamps: set[str] = set()
    for item in top:
        if item.timestamp_label in seen_timestamps:
            continue
        seen_timestamps.add(item.timestamp_label)
        excerpt = item.text.strip()
        if len(excerpt) > 220:
            excerpt = excerpt[:217].rstrip() + "..."
        citations.append(
            Citation(
                timestamp=item.timestamp_label,
                start_seconds=item.start,
                excerpt=excerpt,
            )
        )
    return citations
