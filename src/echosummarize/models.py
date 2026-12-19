"""Pydantic request, response, and domain schemas."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

SummaryMode = Literal["brief", "takeaways", "chapters"]


class TranscriptSegment(BaseModel):
    """A single timestamped transcript cue."""

    start: float = Field(ge=0.0, description="Start time in seconds")
    duration: float = Field(default=0.0, ge=0.0, description="Duration in seconds")
    text: str = Field(min_length=1)

    @property
    def end(self) -> float:
        return self.start + self.duration


class TranscriptChunk(BaseModel):
    """Overlapping chunk of transcript segments preserving timestamp range."""

    chunk_id: int
    start: float = Field(ge=0.0)
    end: float = Field(ge=0.0)
    timestamp_label: str
    text: str


class VideoMetadata(BaseModel):
    """Normalized metadata for a YouTube video or built-in sample."""

    video_id: str
    url: str
    title: str
    channel: str
    duration_seconds: float = Field(default=0.0, ge=0.0)
    thumbnail_url: str | None = None
    is_sample: bool = False


class TakeawayItem(BaseModel):
    """Structured key takeaway item with optional timestamp citation."""

    title: str
    detail: str
    timestamp: str
    start_seconds: float = Field(ge=0.0)


class ChapterItem(BaseModel):
    """Structured timestamped chapter summary."""

    title: str
    start_seconds: float = Field(ge=0.0)
    timestamp: str
    summary: str


class Citation(BaseModel):
    """Grounded citation pointing to a transcript timestamp."""

    timestamp: str
    start_seconds: float = Field(ge=0.0)
    excerpt: str


class SummaryPayload(BaseModel):
    """Structured summary payload varying cleanly by requested mode."""

    mode: SummaryMode
    overview: str
    bullets: list[str] = Field(default_factory=list)
    key_quote: str | None = None
    takeaways: list[TakeawayItem] = Field(default_factory=list)
    chapters: list[ChapterItem] = Field(default_factory=list)
    markdown: str


class SummarizeRequest(BaseModel):
    """Request body for POST /summarize."""

    url: str = Field(min_length=1, max_length=500)
    mode: SummaryMode = "brief"


class SummarizeResponse(BaseModel):
    """Response body for POST /summarize."""

    video: VideoMetadata
    mode: SummaryMode
    summary: SummaryPayload
    markdown: str
    transcript: list[TranscriptSegment]
    transcript_source: Literal["youtube-transcript-api", "yt-dlp-subtitles", "whisper", "sample"]
    model: str
    duration_seconds: float = Field(ge=0.0)


class AskRequest(BaseModel):
    """Request body for POST /ask."""

    question: str = Field(min_length=2, max_length=1000)
    url: str | None = Field(default=None, max_length=500)
    video_id: str | None = Field(default=None, max_length=64)
    transcript: list[TranscriptSegment] | None = None
    sample_mode: bool = False


class AskResponse(BaseModel):
    """Response body for POST /ask."""

    question: str
    answer: str
    citations: list[Citation]
    grounded: bool
    source: Literal["ollama", "sample-retrieval"]
    model: str


class HealthResponse(BaseModel):
    """Response body for GET /health."""

    status: Literal["ok"]
    version: str
    model: str
    ollama_base_url: str
    ollama_reachable: bool
    sample_mode_available: bool = True


class SampleResponse(BaseModel):
    """Response body for GET /sample."""

    video: VideoMetadata
    transcript: list[TranscriptSegment]
    summaries: dict[SummaryMode, SummaryPayload]
    suggested_questions: list[str]
