"""FastAPI application for EchoSummarize."""

from __future__ import annotations

from fastapi import Depends, FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware

from echosummarize import __version__
from echosummarize.config import Settings, get_settings
from echosummarize.llm import (
    ChatOllamaAdapter,
    OllamaUnavailableError,
    TextGenerator,
    check_ollama_reachable,
)
from echosummarize.models import (
    AskRequest,
    AskResponse,
    HealthResponse,
    SampleResponse,
    SummarizeRequest,
    SummarizeResponse,
)
from echosummarize.sample import (
    SAMPLE_TRANSCRIPT,
    SAMPLE_VIDEO_ID,
    answer_sample_question,
    get_sample_payload,
)
from echosummarize.service import answer_question, summarize_segments
from echosummarize.youtube import (
    InvalidYouTubeURLError,
    TranscriptUnavailableError,
    UpstreamFetchError,
    canonical_youtube_url,
    fetch_video_metadata,
    load_youtube_transcript,
)


def get_llm(settings: Settings = Depends(get_settings)) -> TextGenerator:
    """Dependency returning the configured Ollama adapter (override in tests)."""
    return ChatOllamaAdapter(settings)


def create_app() -> FastAPI:
    """Create and configure the FastAPI application."""
    settings = get_settings()
    app = FastAPI(
        title="EchoSummarize API",
        version=__version__,
        description="Local-first YouTube video summarization and timestamped transcript Q&A.",
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.allowed_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["Content-Type", "Accept"],
    )

    @app.get("/health", response_model=HealthResponse)
    def health(cfg: Settings = Depends(get_settings)) -> HealthResponse:
        return HealthResponse(
            status="ok",
            version=__version__,
            model=cfg.ollama_model,
            ollama_base_url=cfg.ollama_base_url,
            ollama_reachable=check_ollama_reachable(cfg.ollama_base_url),
            sample_mode_available=True,
        )

    @app.get("/sample", response_model=SampleResponse)
    def sample() -> SampleResponse:
        return get_sample_payload()

    @app.post("/summarize", response_model=SummarizeResponse)
    def summarize(
        request: SummarizeRequest,
        cfg: Settings = Depends(get_settings),
        llm: TextGenerator = Depends(get_llm),
    ) -> SummarizeResponse:
        try:
            video_id, canonical_url = canonical_youtube_url(request.url)
        except InvalidYouTubeURLError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        try:
            segments, source = load_youtube_transcript(
                canonical_url=canonical_url,
                video_id=video_id,
                enable_audio_fallback=cfg.enable_audio_fallback,
                whisper_model=cfg.whisper_model,
            )
        except TranscriptUnavailableError as exc:
            raise HTTPException(status_code=404, detail=str(exc)) from exc
        except UpstreamFetchError as exc:
            raise HTTPException(status_code=502, detail=str(exc)) from exc

        metadata = fetch_video_metadata(video_id, canonical_url)
        duration = metadata.duration_seconds or max(
            (seg.end for seg in segments), default=0.0
        )

        try:
            summary = summarize_segments(
                segments=segments,
                mode=request.mode,
                llm=llm,
                settings=cfg,
            )
        except OllamaUnavailableError as exc:
            raise HTTPException(status_code=503, detail=str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc

        return SummarizeResponse(
            video=metadata,
            mode=request.mode,
            summary=summary,
            markdown=summary.markdown,
            transcript=segments,
            transcript_source=source,
            model=llm.model_name,
            duration_seconds=duration,
        )

    @app.post("/ask", response_model=AskResponse)
    def ask(
        request: AskRequest,
        cfg: Settings = Depends(get_settings),
        llm: TextGenerator = Depends(get_llm),
    ) -> AskResponse:
        question = request.question.strip()
        if len(question) < 2:
            raise HTTPException(status_code=422, detail="Question must be at least 2 characters.")

        is_sample = request.sample_mode or request.video_id == SAMPLE_VIDEO_ID
        segments = request.transcript

        if segments is None:
            if is_sample:
                segments = SAMPLE_TRANSCRIPT
            elif request.url:
                try:
                    video_id, canonical_url = canonical_youtube_url(request.url)
                except InvalidYouTubeURLError as exc:
                    raise HTTPException(status_code=422, detail=str(exc)) from exc
                try:
                    segments, _ = load_youtube_transcript(
                        canonical_url=canonical_url,
                        video_id=video_id,
                        enable_audio_fallback=cfg.enable_audio_fallback,
                        whisper_model=cfg.whisper_model,
                    )
                except TranscriptUnavailableError as exc:
                    raise HTTPException(status_code=404, detail=str(exc)) from exc
                except UpstreamFetchError as exc:
                    raise HTTPException(status_code=502, detail=str(exc)) from exc
            else:
                raise HTTPException(
                    status_code=422,
                    detail=(
                        "Provide either a YouTube URL, transcript segments, or sample_mode=true."
                    ),
                )

        if not segments:
            raise HTTPException(status_code=422, detail="Transcript cannot be empty.")

        if is_sample and not check_ollama_reachable(cfg.ollama_base_url, timeout=0.6):
            return answer_sample_question(question, segments)

        try:
            return answer_question(
                question=question,
                segments=segments,
                llm=llm,
                settings=cfg,
            )
        except OllamaUnavailableError as exc:
            if is_sample:
                return answer_sample_question(question, segments)
            raise HTTPException(status_code=503, detail=str(exc)) from exc

    return app


app = create_app()
