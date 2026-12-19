"""Runtime configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed application settings for EchoSummarize."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    ollama_model: str = Field(default="qwen3:8b", alias="OLLAMA_MODEL")
    ollama_base_url: str = Field(default="http://localhost:11434", alias="OLLAMA_BASE_URL")
    ollama_temperature: float = Field(default=0.2, ge=0.0, le=2.0, alias="OLLAMA_TEMPERATURE")
    ollama_timeout_seconds: float = Field(default=120.0, gt=0.0, alias="OLLAMA_TIMEOUT_SECONDS")

    allowed_origins_raw: str = Field(
        default="http://localhost:3000,http://127.0.0.1:3000",
        alias="ALLOWED_ORIGINS",
    )

    transcript_chunk_size: int = Field(
        default=4000, ge=400, le=32000, alias="TRANSCRIPT_CHUNK_SIZE"
    )
    transcript_chunk_overlap: int = Field(
        default=400, ge=0, le=4000, alias="TRANSCRIPT_CHUNK_OVERLAP"
    )
    max_transcript_chars: int = Field(default=200000, ge=1000, alias="MAX_TRANSCRIPT_CHARS")
    enable_audio_fallback: bool = Field(default=False, alias="ENABLE_AUDIO_FALLBACK")
    whisper_model: str = Field(default="tiny", alias="WHISPER_MODEL")

    @property
    def allowed_origins(self) -> list[str]:
        """Return sanitized CORS origin allowlist (never empty wildcard with credentials)."""
        origins = [
            origin.strip().rstrip("/")
            for origin in self.allowed_origins_raw.split(",")
            if origin.strip() and origin.strip() != "*"
        ]
        return origins or ["http://localhost:3000"]


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached runtime settings instance."""
    return Settings()
