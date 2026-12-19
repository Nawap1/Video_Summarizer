"""Strict YouTube URL validation, metadata lookup, and transcript extraction."""

from __future__ import annotations

import os
import re
import tempfile
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qs, urlparse

import httpx
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi

from echosummarize.models import TranscriptSegment, VideoMetadata

ALLOWED_YOUTUBE_HOSTS = frozenset(
    {
        "youtube.com",
        "www.youtube.com",
        "m.youtube.com",
        "music.youtube.com",
        "youtu.be",
        "www.youtu.be",
        "www.youtube-nocookie.com",
    }
)
VIDEO_ID_RE = re.compile(r"^[A-Za-z0-9_-]{11}$")
VTT_CUE_RE = re.compile(
    r"(?:(?P<h1>\d{2}):)?(?P<m1>\d{2}):(?P<s1>\d{2})\.(?P<ms1>\d{3})\s+-->\s+"
    r"(?:(?P<h2>\d{2}):)?(?P<m2>\d{2}):(?P<s2>\d{2})\.(?P<ms2>\d{3})"
)
VTT_TAG_RE = re.compile(r"<[^>]+>")


class InvalidYouTubeURLError(ValueError):
    """Raised when a URL is not a valid public YouTube video link."""


class TranscriptUnavailableError(RuntimeError):
    """Raised when no captions/transcript could be extracted for a video."""


class UpstreamFetchError(RuntimeError):
    """Raised when yt-dlp or subtitle retrieval fails upstream."""


def extract_video_id(url: str) -> str:
    """Validate and extract an 11-character YouTube video ID from a URL."""
    raw = (url or "").strip()
    if not raw:
        raise InvalidYouTubeURLError("Please provide a YouTube URL.")

    parsed = urlparse(raw)
    if parsed.scheme not in {"http", "https"}:
        raise InvalidYouTubeURLError("URL must start with http:// or https://.")

    host = (parsed.hostname or "").lower()
    if host not in ALLOWED_YOUTUBE_HOSTS:
        raise InvalidYouTubeURLError(
            "Only YouTube links (youtube.com, youtu.be, /shorts, /embed) are supported."
        )

    candidate: str | None = None
    path_parts = [part for part in parsed.path.split("/") if part]

    if host in {"youtu.be", "www.youtu.be"}:
        if len(path_parts) == 1:
            candidate = path_parts[0]
    elif parsed.path == "/watch":
        values = parse_qs(parsed.query).get("v", [])
        if values:
            candidate = values[0]
    elif len(path_parts) >= 2 and path_parts[0] in {"shorts", "embed", "live", "v"}:
        candidate = path_parts[1]

    if not candidate or not VIDEO_ID_RE.fullmatch(candidate):
        raise InvalidYouTubeURLError(
            "Could not find a valid 11-character YouTube video ID in that URL."
        )
    return candidate


def canonical_youtube_url(url: str) -> tuple[str, str]:
    """Return ``(video_id, canonical_url)`` for a validated YouTube link."""
    video_id = extract_video_id(url)
    return video_id, f"https://www.youtube.com/watch?v={video_id}"


def _vtt_time_to_seconds(hours: str | None, minutes: str, seconds: str, millis: str) -> float:
    return int(hours or 0) * 3600 + int(minutes) * 60 + int(seconds) + int(millis) / 1000.0


def parse_vtt_to_segments(raw_vtt: str) -> list[TranscriptSegment]:
    """Parse WebVTT captions into deduplicated timestamped ``TranscriptSegment`` items."""
    lines = raw_vtt.splitlines()
    segments: list[TranscriptSegment] = []
    cue_start: float | None = None
    cue_end: float | None = None
    cue_lines: list[str] = []
    last_text = ""

    def _flush() -> None:
        nonlocal last_text
        if cue_start is None or not cue_lines:
            return
        text = VTT_TAG_RE.sub("", " ".join(cue_lines))
        text = re.sub(r"\s+", " ", text).strip()
        if not text or text == last_text:
            return
        duration = max(0.0, (cue_end or cue_start) - cue_start)
        segments.append(TranscriptSegment(start=cue_start, duration=duration, text=text))
        last_text = text

    for line in lines:
        stripped = line.strip()
        if not stripped:
            _flush()
            cue_start = None
            cue_end = None
            cue_lines = []
            continue
        if stripped.startswith(("WEBVTT", "Kind:", "Language:", "NOTE")):
            continue
        match = VTT_CUE_RE.match(stripped)
        if match:
            _flush()
            cue_lines = []
            cue_start = _vtt_time_to_seconds(
                match.group("h1"), match.group("m1"), match.group("s1"), match.group("ms1")
            )
            cue_end = _vtt_time_to_seconds(
                match.group("h2"), match.group("m2"), match.group("s2"), match.group("ms2")
            )
            continue
        if cue_start is not None:
            cue_lines.append(stripped)

    _flush()
    return segments


def fetch_video_metadata(video_id: str, canonical_url: str) -> VideoMetadata:
    """Fetch video metadata via yt-dlp without downloading media."""
    opts = {"quiet": True, "no_warnings": True, "skip_download": True}
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(canonical_url, download=False)
        return VideoMetadata(
            video_id=video_id,
            url=canonical_url,
            title=str(info.get("title") or f"YouTube Video ({video_id})"),
            channel=str(info.get("uploader") or info.get("channel") or "YouTube"),
            duration_seconds=float(info.get("duration") or 0.0),
            thumbnail_url=info.get("thumbnail"),
            is_sample=False,
        )
    except Exception:
        return VideoMetadata(
            video_id=video_id,
            url=canonical_url,
            title=f"YouTube Video ({video_id})",
            channel="YouTube",
            duration_seconds=0.0,
            thumbnail_url=f"https://i.ytimg.com/vi/{video_id}/hqdefault.jpg",
            is_sample=False,
        )


def _normalize_transcript_item(item: object) -> TranscriptSegment | None:
    if isinstance(item, dict):
        text = str(item.get("text", "")).replace("\n", " ").strip()
        start = float(item.get("start", 0.0))
        duration = float(item.get("duration", 0.0))
    else:
        text = str(getattr(item, "text", "")).replace("\n", " ").strip()
        start = float(getattr(item, "start", 0.0))
        duration = float(getattr(item, "duration", 0.0))
    if not text:
        return None
    return TranscriptSegment(start=max(0.0, start), duration=max(0.0, duration), text=text)


def fetch_transcript_via_api(
    video_id: str,
    languages: tuple[str, ...] = ("en", "en-US", "en-GB"),
) -> list[TranscriptSegment]:
    """Fetch timestamped transcript using youtube-transcript-api (v1+ and v0.6 compatible)."""
    api = YouTubeTranscriptApi()
    if hasattr(api, "fetch"):
        fetched = api.fetch(video_id, languages=list(languages))
        raw_items = list(fetched)
    else:
        raw_items = YouTubeTranscriptApi.get_transcript(video_id, languages=list(languages))

    segments = [seg for item in raw_items if (seg := _normalize_transcript_item(item)) is not None]
    return segments


def fetch_transcript_via_ytdlp(canonical_url: str) -> list[TranscriptSegment]:
    """Fallback subtitle extraction via yt-dlp VTT metadata."""
    opts = {
        "writesubtitles": True,
        "writeautomaticsub": True,
        "subtitleslangs": ["en", "en-orig"],
        "subtitlesformat": "vtt",
        "skip_download": True,
        "quiet": True,
        "no_warnings": True,
    }
    try:
        with yt_dlp.YoutubeDL(opts) as ydl:
            info = ydl.extract_info(canonical_url, download=False)
    except Exception as exc:
        raise UpstreamFetchError(f"Failed to fetch video subtitles via yt-dlp: {exc}") from exc

    requested = info.get("requested_subtitles") or {}
    for sub_info in requested.values():
        sub_url = sub_info.get("url")
        if not sub_url:
            continue
        response = httpx.get(sub_url, timeout=20.0, follow_redirects=True)
        if response.status_code == 200 and response.text.strip():
            segments = parse_vtt_to_segments(response.text)
            if segments:
                return segments
    return []


def transcribe_audio_fallback(
    canonical_url: str,
    whisper_model: str = "tiny",
) -> list[TranscriptSegment]:
    """Optional audio download + faster-whisper transcription fallback."""
    try:
        from faster_whisper import WhisperModel
    except ImportError as exc:
        raise TranscriptUnavailableError(
            "No captions found and optional faster-whisper dependency is not installed. "
            "Install with: uv sync --extra whisper"
        ) from exc

    with tempfile.TemporaryDirectory(prefix="echosummarize_") as tmpdir:
        out_tmpl = os.path.join(tmpdir, "audio.%(ext)s")
        opts = {
            "format": "bestaudio/best",
            "outtmpl": out_tmpl,
            "quiet": True,
            "no_warnings": True,
        }
        with yt_dlp.YoutubeDL(opts) as ydl:
            ydl.download([canonical_url])
        files = list(Path(tmpdir).glob("audio.*"))
        if not files:
            raise TranscriptUnavailableError("Audio download did not produce a media file.")

        model = WhisperModel(whisper_model, device="cpu", compute_type="int8")
        raw_segments, _ = model.transcribe(str(files[0]), beam_size=1)
        segments = [
            TranscriptSegment(
                start=max(0.0, float(seg.start)),
                duration=max(0.0, float(seg.end - seg.start)),
                text=seg.text.strip(),
            )
            for seg in raw_segments
            if seg.text.strip()
        ]
        if not segments:
            raise TranscriptUnavailableError("Whisper returned an empty transcript.")
        return segments


TranscriptSource = Literal["youtube-transcript-api", "yt-dlp-subtitles", "whisper"]


def load_youtube_transcript(
    canonical_url: str,
    video_id: str,
    enable_audio_fallback: bool = False,
    whisper_model: str = "tiny",
) -> tuple[list[TranscriptSegment], TranscriptSource]:
    """Fetch timestamped transcript using fast API first, then yt-dlp, then optional Whisper."""
    try:
        segments = fetch_transcript_via_api(video_id)
        if segments:
            return segments, "youtube-transcript-api"
    except Exception:
        pass

    try:
        segments = fetch_transcript_via_ytdlp(canonical_url)
        if segments:
            return segments, "yt-dlp-subtitles"
    except UpstreamFetchError:
        if not enable_audio_fallback:
            raise

    if enable_audio_fallback:
        return transcribe_audio_fallback(canonical_url, whisper_model=whisper_model), "whisper"

    raise TranscriptUnavailableError(
        "No English transcript or captions were found for this video. "
        "Enable ENABLE_AUDIO_FALLBACK=true with the optional whisper extra to transcribe audio."
    )
