"""Built-in synthetic sample transcript and summaries for offline UI exploration."""

from __future__ import annotations

from echosummarize.chunking import build_citations_from_segments
from echosummarize.models import (
    AskResponse,
    ChapterItem,
    SampleResponse,
    SummaryMode,
    SummaryPayload,
    TakeawayItem,
    TranscriptSegment,
    VideoMetadata,
)

SAMPLE_VIDEO_ID = "sample-local-agents"
SAMPLE_VIDEO_URL = "https://www.youtube.com/watch?v=sample-demo"

SAMPLE_VIDEO = VideoMetadata(
    video_id=SAMPLE_VIDEO_ID,
    url=SAMPLE_VIDEO_URL,
    title="Designing Reliable Local AI Agents: From RAG Loops to Release Gates",
    channel="EchoSummarize Sample Session",
    duration_seconds=1120.0,
    thumbnail_url=None,
    is_sample=True,
)

SAMPLE_TRANSCRIPT: list[TranscriptSegment] = [
    TranscriptSegment(
        start=0.0,
        duration=48.0,
        text=(
            "Welcome everyone. Today we are walking through how to ship local-first AI agents "
            "that remain dependable after the first demo. Most prototypes look impressive on "
            "three curated prompts and quietly break the moment a real user pastes messy input."
        ),
    ),
    TranscriptSegment(
        start=62.0,
        duration=58.0,
        text=(
            "The first mistake teams make is treating the language model as the whole pipeline. "
            "In practice, eighty percent of reliability comes from boring engineering around it: "
            "strict input validation, bounded retries, deterministic parsers, and clear error "
            "states when the upstream model or transcript API is offline."
        ),
    ),
    TranscriptSegment(
        start=135.0,
        duration=64.0,
        text=(
            "When you process long videos or documents, chunking strategy determines whether "
            "citations feel trustworthy. If you strip timestamps before splitting text, the model "
            "can still write a plausible paragraph, but the reader has zero way to verify a claim "
            "or jump back to the exact sentence that supported it."
        ),
    ),
    TranscriptSegment(
        start=218.0,
        duration=62.0,
        text=(
            "We solve this by keeping segment boundaries intact while packing overlapping windows. "
            "Each chunk carries its exact start and end seconds as structured metadata. That way "
            "retrieval hands the model both the excerpt text and canonical MM:SS labels, and the "
            "frontend can highlight the matching line on click."
        ),
    ),
    TranscriptSegment(
        start=304.0,
        duration=68.0,
        text=(
            "Let us talk about local model selection in Ollama. Smaller quantized models such as "
            "Qwen3 8B run comfortably on a modern laptop with sixteen gigabytes of RAM and avoid "
            "per-token API bills. The tradeoff is structured output sensitivity, so you should "
            "strip thinking tags, validate JSON with Pydantic, and keep a clean prose fallback."
        ),
    ),
    TranscriptSegment(
        start=395.0,
        duration=65.0,
        text=(
            "For retrieval on short transcripts under thirty minutes, heavy vector databases are "
            "often unnecessary overhead. Lexical scoring with TF-IDF weighting and stopword "
            "filtering executes in under two milliseconds locally, requires zero embedding model "
            "downloads, and handles exact technical identifiers better than fuzzy embeddings."
        ),
    ),
    TranscriptSegment(
        start=488.0,
        duration=66.0,
        text=(
            "Once your transcript gets longer than a few hours, hybrid retrieval earns its keep. "
            "Combining lexical scores for names, flags, and numbers with dense embeddings for "
            "conceptual phrasing closes the recall gap without forcing every user to bootstrap "
            "a database just to inspect a ten-minute conference talk."
        ),
    ),
    TranscriptSegment(
        start=582.0,
        duration=64.0,
        text=(
            "Now compare three summary formats: executive brief, key takeaways, and timestamped "
            "chapters. People rarely want one generic wall of text. A busy reviewer scans a "
            "four-bullet brief in twenty seconds, while someone studying a tutorial jumps directly "
            "to chapters and asks targeted follow-up questions."
        ),
    ),
    TranscriptSegment(
        start=670.0,
        duration=70.0,
        text=(
            "Groundedness starts in the prompt and finishes in verification. Every Q&A call should "
            "instruct the model to answer only from the supplied transcript excerpts and say when "
            "the source does not contain the answer. Even better, return citations separately from "
            "generated prose so users can audit the raw transcript directly."
        ),
    ),
    TranscriptSegment(
        start=765.0,
        duration=68.0,
        text=(
            "Do not underestimate offline testability. If your test suite calls live YouTube or a "
            "running GPU server, CI becomes flaky and contributors stop running tests. Protocol "
            "boundaries let pytest inject fake providers to check URL validation, chunk overlap, "
            "JSON parsing, citation extraction, and HTTP 503 degradation in under a second."
        ),
    ),
    TranscriptSegment(
        start=860.0,
        duration=66.0,
        text=(
            "Finally, treat release readiness as a hard gate instead of a gut check. Measure parse "
            "rate, citation coverage, latency budgets, and regression cases before changing a "
            "prompt or swapping models. When a new model improves style but drops accuracy, "
            "the gate blocks the rollout automatically."
        ),
    ),
    TranscriptSegment(
        start=955.0,
        duration=72.0,
        text=(
            "A realistic rollout checklist includes strict CORS allowlists, typed environment "
            "configuration, honest limitations in the README, and an interactive sample dataset. "
            "That lets visitors evaluate the complete reading and Q&A experience immediately "
            "before downloading a five-gigabyte local model."
        ),
    ),
    TranscriptSegment(
        start=1048.0,
        duration=72.0,
        text=(
            "To wrap up: optimize for trust over theatrical AI effects. Fast grounded answers, "
            "verifiable timestamps, clean markdown export, and predictable local execution beat "
            "flashy typewriter animations every single time. Thanks for watching."
        ),
    ),
]

_BRIEF_SUMMARY = SummaryPayload(
    mode="brief",
    overview=(
        "This session outlines how to move local-first AI agents from fragile demos to dependable "
        "tools by pairing Ollama models with disciplined engineering: strict validation, "
        "timestamp-preserving chunking, lexical retrieval, and offline regression gates."
    ),
    bullets=[
        "Treat the LLM as one stage in a typed pipeline with URL validation, bounded retries, "
        "Pydantic JSON validation, and explicit 503 error states when Ollama is unreachable.",
        "Preserve segment timestamps during chunking so every chapter and Q&A citation resolves "
        "back to an exact, clickable line in the transcript.",
        "Use fast TF-IDF lexical retrieval for talks under 30 minutes to eliminate embedding "
        "downloads while retaining crisp recall on technical names and flags.",
        "Ship offline pytest coverage, strict CORS allowlists, and a built-in sample mode so "
        "reviewers can verify the workflow before pulling a local model.",
    ],
    key_quote=(
        "Optimize for trust over theatrical AI effects. Fast grounded answers, verifiable "
        "timestamps, clean markdown export, and predictable local execution beat flashy "
        "typewriter animations every single time."
    ),
    markdown=(
        "## Executive Brief\n\n"
        "This session outlines how to move local-first AI agents from fragile demos to dependable "
        "tools by pairing Ollama models with disciplined engineering: strict validation, "
        "timestamp-preserving chunking, lightweight lexical retrieval, and offline regression "
        "gates.\n\n"
        "### Key Points\n"
        "- Treat the LLM as one stage in a typed pipeline with URL validation, bounded retries, "
        "Pydantic JSON validation, and explicit 503 error states when Ollama is unreachable.\n"
        "- Preserve segment timestamps during chunking so every chapter and Q&A citation resolves "
        "back to an exact, clickable line in the transcript.\n"
        "- Use fast TF-IDF lexical retrieval for talks under 30 minutes to eliminate embedding "
        "downloads while retaining crisp recall on technical names and flags.\n"
        "- Ship offline pytest coverage, strict CORS allowlists, and a built-in sample mode so "
        "reviewers can verify the workflow before pulling a local model.\n\n"
        "> \"Optimize for trust over theatrical AI effects. Fast grounded answers, verifiable "
        "timestamps, clean markdown export, and predictable local execution beat flashy "
        "typewriter animations every single time.\""
    ),
)

_TAKEAWAYS_ITEMS = [
    TakeawayItem(
        title="Boring guardrails drive most production reliability",
        detail=(
            "Strict input validation, bounded retries, deterministic parsers, and clear offline "
            "degradation account for far more stability than prompt tweaks alone."
        ),
        timestamp="01:02",
        start_seconds=62.0,
    ),
    TakeawayItem(
        title="Keep timestamps attached through chunking",
        detail=(
            "Packing overlapping windows while preserving exact segment start/end seconds lets "
            "the UI link every summary point and Q&A answer straight back to the source cue."
        ),
        timestamp="03:38",
        start_seconds=218.0,
    ),
    TakeawayItem(
        title="Harden local Qwen3 / Ollama output parsing",
        detail=(
            "8B quantized models run locally on 16 GB RAM with zero token fees, but require "
            "stripping thinking tags, validating JSON schemas, and keeping clean prose fallbacks."
        ),
        timestamp="05:04",
        start_seconds=304.0,
    ),
    TakeawayItem(
        title="Skip vector databases for short talks",
        detail=(
            "TF-IDF lexical scoring finishes in under 2 ms locally, needs no embedding model "
            "download, and excels on exact technical terms before hybrid search becomes necessary."
        ),
        timestamp="06:35",
        start_seconds=395.0,
    ),
    TakeawayItem(
        title="Separate raw citations from generated prose",
        detail=(
            "Returning timestamped excerpts alongside the answer lets readers verify claims "
            "directly instead of trusting model confidence."
        ),
        timestamp="11:10",
        start_seconds=670.0,
    ),
    TakeawayItem(
        title="Enforce regression gates before swapping models",
        detail=(
            "Track parse rate, citation coverage, and latency in offline CI so style gains "
            "never hide a drop in factual grounding."
        ),
        timestamp="14:20",
        start_seconds=860.0,
    ),
]

_TAKEAWAYS_SUMMARY = SummaryPayload(
    mode="takeaways",
    overview=(
        "Six practical engineering decisions for building dependable local video summarization "
        "and grounded transcript Q&A systems without paid API dependencies."
    ),
    takeaways=_TAKEAWAYS_ITEMS,
    markdown=(
        "## Key Takeaways\n\n"
        + "\n".join(
            f"{idx}. **{item.title}** (`{item.timestamp}`) — {item.detail}"
            for idx, item in enumerate(_TAKEAWAYS_ITEMS, start=1)
        )
    ),
)

_CHAPTER_ITEMS = [
    ChapterItem(
        title="Why prototypes break in real use",
        start_seconds=0.0,
        timestamp="00:00",
        summary=(
            "Contrasts curated demo prompts with messy real-world inputs and frames reliability "
            "around validation, retries, and transparent error states."
        ),
    ),
    ChapterItem(
        title="Timestamp-preserving chunking",
        start_seconds=135.0,
        timestamp="02:15",
        summary=(
            "Explains why stripping timestamps ruins trust and shows how overlapping windows "
            "retain exact start/end metadata for clickable line highlights."
        ),
    ),
    ChapterItem(
        title="Local model tradeoffs with Ollama",
        start_seconds=304.0,
        timestamp="05:04",
        summary=(
            "Covers running Qwen3 8B on laptop hardware, handling thinking tags, and validating "
            "structured JSON output with Pydantic."
        ),
    ),
    ChapterItem(
        title="Lexical vs. hybrid retrieval",
        start_seconds=395.0,
        timestamp="06:35",
        summary=(
            "Recommends zero-dependency TF-IDF scoring under 30 minutes and hybrid lexical + "
            "dense retrieval once archives stretch across hours."
        ),
    ),
    ChapterItem(
        title="Multi-mode summaries and grounding",
        start_seconds=582.0,
        timestamp="09:42",
        summary=(
            "Maps brief, takeaway, and chapter formats to distinct reader intents and separates "
            "raw transcript citations from generated answers."
        ),
    ),
    ChapterItem(
        title="Offline CI and release gates",
        start_seconds=765.0,
        timestamp="12:45",
        summary=(
            "Uses protocol injection for fast offline pytest suites, tracks citation coverage, "
            "and ships a sample mode for zero-setup evaluation."
        ),
    ),
    ChapterItem(
        title="Closing principles",
        start_seconds=1048.0,
        timestamp="17:28",
        summary=(
            "Reinforces prioritizing verifiable timestamps, markdown export, and predictable "
            "execution over theatrical UI effects."
        ),
    ),
]

_CHAPTERS_SUMMARY = SummaryPayload(
    mode="chapters",
    overview=(
        "Seven structured chapters covering the full 18:40 walkthrough from pipeline "
        "validation through grounded Q&A and automated release gates."
    ),
    chapters=_CHAPTER_ITEMS,
    markdown=(
        "## Timestamped Chapters\n\n"
        + "\n".join(
            f"- **`{ch.timestamp}` {ch.title}** — {ch.summary}"
            for ch in _CHAPTER_ITEMS
        )
    ),
)

SAMPLE_SUMMARIES: dict[SummaryMode, SummaryPayload] = {
    "brief": _BRIEF_SUMMARY,
    "takeaways": _TAKEAWAYS_SUMMARY,
    "chapters": _CHAPTERS_SUMMARY,
}

SAMPLE_SUGGESTED_QUESTIONS: list[str] = [
    "Why does the speaker skip vector databases for short talks?",
    "How should timestamp metadata survive chunking?",
    "What tradeoffs come with running Qwen3 8B locally in Ollama?",
    "What belongs in the release readiness checklist?",
]


def get_sample_payload() -> SampleResponse:
    """Return the built-in synthetic sample talk, summaries, and starter questions."""
    return SampleResponse(
        video=SAMPLE_VIDEO,
        transcript=SAMPLE_TRANSCRIPT,
        summaries=SAMPLE_SUMMARIES,
        suggested_questions=SAMPLE_SUGGESTED_QUESTIONS,
    )


def answer_sample_question(
    question: str,
    transcript: list[TranscriptSegment] | None = None,
) -> AskResponse:
    """Produce a grounded extractive answer for offline sample exploration."""
    segments = transcript or SAMPLE_TRANSCRIPT
    citations = build_citations_from_segments(question, segments, top_k=3)
    if not citations:
        return AskResponse(
            question=question,
            answer="The sample transcript does not contain matching details for that question.",
            citations=[],
            grounded=False,
            source="sample-retrieval",
            model="sample-extractive",
        )

    lead = citations[0]
    if len(citations) > 1:
        supporting = ", ".join(c.timestamp for c in citations[1:])
        answer = (
            f"Based on the sample transcript at [{lead.timestamp}], {lead.excerpt} "
            f"Additional related context appears at {supporting}."
        )
    else:
        answer = f"Based on the sample transcript at [{lead.timestamp}], {lead.excerpt}"

    return AskResponse(
        question=question,
        answer=answer,
        citations=citations,
        grounded=True,
        source="sample-retrieval",
        model="sample-extractive",
    )
