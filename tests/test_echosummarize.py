"""Offline pytest suite for EchoSummarize backend."""

from __future__ import annotations

import json
from dataclasses import dataclass

import pytest
from fastapi.testclient import TestClient

from echosummarize.api import create_app, get_llm
from echosummarize.chunking import (
    build_citations_from_segments,
    chunk_transcript,
    format_timestamp,
    retrieve_relevant_chunks,
)
from echosummarize.config import Settings, get_settings
from echosummarize.llm import OllamaUnavailableError, extract_json_object, strip_thinking_tags
from echosummarize.models import TranscriptSegment, VideoMetadata
from echosummarize.sample import SAMPLE_TRANSCRIPT, SAMPLE_VIDEO_ID
from echosummarize.service import answer_question, summarize_segments
from echosummarize.youtube import (
    InvalidYouTubeURLError,
    TranscriptUnavailableError,
    UpstreamFetchError,
    canonical_youtube_url,
    extract_video_id,
    parse_vtt_to_segments,
)


@dataclass
class FakeLLM:
    """Deterministic fake LLM for offline unit and API tests."""

    responses: list[str]
    model_name: str = "fake-qwen3:8b"
    calls: list[tuple[str, str]] | None = None

    def __post_init__(self) -> None:
        self.calls = []
        self._index = 0

    def invoke(self, system_prompt: str, user_prompt: str) -> str:
        assert self.calls is not None
        self.calls.append((system_prompt, user_prompt))
        if not self.responses:
            raise OllamaUnavailableError("Ollama offline (mocked)")
        idx = min(self._index, len(self.responses) - 1)
        self._index += 1
        return self.responses[idx]


@pytest.fixture
def test_settings() -> Settings:
    return Settings(
        OLLAMA_MODEL="qwen3:8b",
        OLLAMA_BASE_URL="http://localhost:11434",
        ALLOWED_ORIGINS="http://localhost:3000,http://127.0.0.1:3000",
        TRANSCRIPT_CHUNK_SIZE=1200,
        TRANSCRIPT_CHUNK_OVERLAP=200,
    )


@pytest.fixture
def client(test_settings: Settings) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    return TestClient(app)


# --- URL validation & VTT parsing ---


@pytest.mark.parametrize(
    ("url", "expected_id"),
    [
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtube.com/watch?v=dQw4w9WgXcQ&t=42s", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/shorts/abcDEF123_-", "abcDEF123_-"),
        ("https://www.youtube.com/embed/abcDEF123_-?start=10", "abcDEF123_-"),
        ("https://m.youtube.com/watch?v=12345678901", "12345678901"),
    ],
)
def test_extract_video_id_valid(url: str, expected_id: str) -> None:
    assert extract_video_id(url) == expected_id
    vid, canonical = canonical_youtube_url(url)
    assert vid == expected_id
    assert canonical == f"https://www.youtube.com/watch?v={expected_id}"


@pytest.mark.parametrize(
    "bad_url",
    [
        "",
        "not-a-url",
        "javascript:alert(1)",
        "ftp://youtube.com/watch?v=dQw4w9WgXcQ",
        "https://evil.com/watch?v=dQw4w9WgXcQ",
        "https://youtube.com.evil.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=short",
        "https://youtu.be/too_long_video_id_123",
        "https://www.youtube.com/playlist?list=PL12345",
    ],
)
def test_extract_video_id_invalid(bad_url: str) -> None:
    with pytest.raises(InvalidYouTubeURLError):
        extract_video_id(bad_url)


def test_parse_vtt_to_segments() -> None:
    raw = """WEBVTT
Kind: captions
Language: en

00:00:01.000 --> 00:00:04.500
<c>Hello</c> everyone welcome

00:00:04.500 --> 00:00:07.000
Hello everyone welcome

00:01:02.250 --> 00:01:06.000
Today we discuss local agents.
"""
    segments = parse_vtt_to_segments(raw)
    assert len(segments) == 2
    assert segments[0].start == pytest.approx(1.0)
    assert segments[0].text == "Hello everyone welcome"
    assert segments[1].start == pytest.approx(62.25)
    assert segments[1].text == "Today we discuss local agents."


# --- Chunking & retrieval ---


def test_format_timestamp() -> None:
    assert format_timestamp(0) == "00:00"
    assert format_timestamp(65) == "01:05"
    assert format_timestamp(3661) == "1:01:01"


def test_chunk_transcript_preserves_timestamps_and_overlap() -> None:
    segments = [
        TranscriptSegment(start=i * 30.0, duration=28.0, text=f"Segment {i} " + "word " * 60)
        for i in range(6)
    ]
    chunks = chunk_transcript(segments, chunk_size=700, chunk_overlap=350)
    assert len(chunks) >= 2
    assert chunks[0].start == 0.0
    assert chunks[0].timestamp_label == "00:00"
    assert chunks[-1].end == pytest.approx(178.0)
    # Verify overlap carries a line boundary from chunk 0 into chunk 1
    assert any(line in chunks[1].text for line in chunks[0].text.splitlines()[-2:])


def test_chunk_transcript_splits_oversized_single_segment() -> None:
    long_seg = TranscriptSegment(start=12.0, duration=120.0, text="alpha beta gamma. " * 200)
    chunks = chunk_transcript([long_seg], chunk_size=600, chunk_overlap=100)
    assert len(chunks) > 2
    assert all(c.start == 12.0 for c in chunks)


def test_retrieve_relevant_chunks_and_citations() -> None:
    chunks = chunk_transcript(SAMPLE_TRANSCRIPT, chunk_size=900, chunk_overlap=150)
    hits = retrieve_relevant_chunks(
        "Why skip vector databases for short talks?", chunks, top_k=2
    )
    assert hits
    assert "vector databases" in hits[0].text.lower()

    citations = build_citations_from_segments(
        "What about Qwen3 thinking tags in Ollama?", SAMPLE_TRANSCRIPT, top_k=3
    )
    assert citations
    assert citations[0].timestamp == "05:04"


# --- LLM output parsing & service logic ---


def test_strip_thinking_tags_and_extract_json() -> None:
    raw = '<think>internal reasoning</think>\n```json\n{"overview": "Clean summary."}\n```'
    assert strip_thinking_tags(raw).startswith("```json")
    assert extract_json_object(raw) == {"overview": "Clean summary."}


def test_summarize_segments_all_modes(test_settings: Settings) -> None:
    brief_llm = FakeLLM(
        [
            json.dumps(
                {
                    "overview": "Concise brief overview.",
                    "bullets": ["Point one", "Point two"],
                    "key_quote": "Trust beats theater.",
                }
            )
        ]
    )
    brief = summarize_segments(SAMPLE_TRANSCRIPT[:2], "brief", brief_llm, test_settings)
    assert brief.mode == "brief"
    assert brief.overview == "Concise brief overview."
    assert len(brief.bullets) == 2
    assert "## Executive Brief" in brief.markdown

    takeaways_llm = FakeLLM(
        [
            json.dumps(
                {
                    "overview": "Core lessons.",
                    "takeaways": [
                        {
                            "title": "Validate inputs",
                            "detail": "Reject bad URLs early.",
                            "start_seconds": 62,
                            "timestamp": "01:02",
                        }
                    ],
                }
            )
        ]
    )
    takeaways = summarize_segments(
        SAMPLE_TRANSCRIPT[:2], "takeaways", takeaways_llm, test_settings
    )
    assert takeaways.mode == "takeaways"
    assert takeaways.takeaways[0].timestamp == "01:02"
    assert "01:02" in takeaways.markdown

    chapters_llm = FakeLLM(
        [
            json.dumps(
                {
                    "overview": "Chapter outline.",
                    "chapters": [
                        {
                            "title": "Intro",
                            "start_seconds": 0,
                            "timestamp": "00:00",
                            "summary": "Sets the stage.",
                        }
                    ],
                }
            )
        ]
    )
    chapters = summarize_segments(
        SAMPLE_TRANSCRIPT[:2], "chapters", chapters_llm, test_settings
    )
    assert chapters.mode == "chapters"
    assert chapters.chapters[0].title == "Intro"
    assert "## Timestamped Chapters" in chapters.markdown


def test_summarize_segments_map_reduce_and_prose_fallback(test_settings: Settings) -> None:
    # Force multi-chunk map step with a small chunk size
    cfg = test_settings.model_copy(
        update={"transcript_chunk_size": 500, "transcript_chunk_overlap": 50}
    )
    llm = FakeLLM(["- [00:00] Intro note", "- [01:02] Guardrails note", "Plain prose summary."])
    payload = summarize_segments(SAMPLE_TRANSCRIPT[:4], "brief", llm, cfg)
    assert llm.calls is not None and len(llm.calls) >= 3
    assert payload.overview == "Plain prose summary."


def test_answer_question_with_citations(test_settings: Settings) -> None:
    llm = FakeLLM(
        [
            json.dumps(
                {
                    "answer": "Lexical TF-IDF scoring avoids embedding downloads [06:35].",
                    "grounded": True,
                    "cited_timestamps": ["06:35"],
                }
            )
        ]
    )
    resp = answer_question(
        "Why avoid vector databases?", SAMPLE_TRANSCRIPT, llm, test_settings
    )
    assert resp.grounded is True
    assert resp.source == "ollama"
    assert resp.citations[0].timestamp == "06:35"
    assert resp.citations[0].start_seconds == 395.0


# --- FastAPI endpoints ---


def test_health_endpoint(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("echosummarize.api.check_ollama_reachable", lambda url: False)
    res = client.get("/health")
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["model"] == "qwen3:8b"
    assert body["ollama_reachable"] is False
    assert body["sample_mode_available"] is True


def test_cors_does_not_allow_wildcard_with_credentials(client: TestClient) -> None:
    res = client.options(
        "/health",
        headers={
            "Origin": "http://localhost:3000",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert res.headers.get("access-control-allow-origin") == "http://localhost:3000"
    assert res.headers.get("access-control-allow-credentials") != "true"

    bad = client.options(
        "/health",
        headers={
            "Origin": "https://untrusted.example",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert bad.headers.get("access-control-allow-origin") is None


def test_sample_endpoint_returns_all_modes(client: TestClient) -> None:
    res = client.get("/sample")
    assert res.status_code == 200
    body = res.json()
    assert body["video"]["is_sample"] is True
    assert set(body["summaries"].keys()) == {"brief", "takeaways", "chapters"}
    assert len(body["transcript"]) >= 10
    assert len(body["suggested_questions"]) >= 3


def test_summarize_endpoint_success_and_errors(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    app = client.app
    fake_llm = FakeLLM(
        [
            json.dumps(
                {
                    "overview": "Great summary.",
                    "bullets": ["First point"],
                    "key_quote": "Quote line",
                }
            )
        ]
    )
    app.dependency_overrides[get_llm] = lambda: fake_llm

    monkeypatch.setattr(
        "echosummarize.api.load_youtube_transcript",
        lambda **kwargs: (SAMPLE_TRANSCRIPT[:2], "youtube-transcript-api"),
    )
    monkeypatch.setattr(
        "echosummarize.api.fetch_video_metadata",
        lambda vid, url: VideoMetadata(
            video_id=vid,
            url=url,
            title="Mock Video",
            channel="Mock Channel",
            duration_seconds=120.0,
        ),
    )

    ok = client.post(
        "/summarize",
        json={"url": "https://youtu.be/dQw4w9WgXcQ", "mode": "brief"},
    )
    assert ok.status_code == 200
    assert ok.json()["summary"]["overview"] == "Great summary."
    assert ok.json()["transcript_source"] == "youtube-transcript-api"

    invalid = client.post("/summarize", json={"url": "https://example.com/nope", "mode": "brief"})
    assert invalid.status_code == 422

    def raise_missing(**kwargs):
        raise TranscriptUnavailableError("No captions")

    monkeypatch.setattr("echosummarize.api.load_youtube_transcript", raise_missing)
    missing = client.post("/summarize", json={"url": "https://youtu.be/dQw4w9WgXcQ"})
    assert missing.status_code == 404

    def raise_upstream(**kwargs):
        raise UpstreamFetchError("yt-dlp failed")

    monkeypatch.setattr("echosummarize.api.load_youtube_transcript", raise_upstream)
    upstream = client.post("/summarize", json={"url": "https://youtu.be/dQw4w9WgXcQ"})
    assert upstream.status_code == 502

    monkeypatch.setattr(
        "echosummarize.api.load_youtube_transcript",
        lambda **kwargs: (SAMPLE_TRANSCRIPT[:2], "youtube-transcript-api"),
    )
    app.dependency_overrides[get_llm] = lambda: FakeLLM([])
    down = client.post("/summarize", json={"url": "https://youtu.be/dQw4w9WgXcQ"})
    assert down.status_code == 503


def test_ask_endpoint_sample_and_ollama_errors(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr("echosummarize.api.check_ollama_reachable", lambda url, timeout=0.6: False)

    sample_res = client.post(
        "/ask",
        json={
            "question": "Why skip vector databases?",
            "video_id": SAMPLE_VIDEO_ID,
            "sample_mode": True,
        },
    )
    assert sample_res.status_code == 200
    data = sample_res.json()
    assert data["source"] == "sample-retrieval"
    assert data["grounded"] is True
    assert data["citations"]

    missing_source = client.post("/ask", json={"question": "What happened?"})
    assert missing_source.status_code == 422

    client.app.dependency_overrides[get_llm] = lambda: FakeLLM([])
    real_down = client.post(
        "/ask",
        json={
            "question": "What happened?",
            "transcript": [seg.model_dump() for seg in SAMPLE_TRANSCRIPT[:2]],
        },
    )
    assert real_down.status_code == 503
