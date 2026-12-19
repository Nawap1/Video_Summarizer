"""Modern Ollama LLM adapter (langchain-ollama) and structured output parsing."""

from __future__ import annotations

import json
import re
from typing import Protocol

import httpx
from langchain_core.prompts import ChatPromptTemplate
from langchain_ollama import ChatOllama

from echosummarize.config import Settings

THINK_BLOCK_RE = re.compile(r"<think>.*?</think>", re.DOTALL | re.IGNORECASE)
CODE_FENCE_RE = re.compile(r"```(?:json)?\s*(.*?)```", re.DOTALL | re.IGNORECASE)


class OllamaUnavailableError(RuntimeError):
    """Raised when the configured Ollama server cannot be reached."""


class TextGenerator(Protocol):
    """Protocol implemented by ChatOllamaAdapter and test fakes."""

    model_name: str

    def invoke(self, system_prompt: str, user_prompt: str) -> str:
        """Generate a response string for the provided system and user prompts."""


class ChatOllamaAdapter:
    """Thin wrapper over langchain-ollama's ChatOllama with LCEL invocation."""

    def __init__(self, settings: Settings) -> None:
        self.model_name = settings.ollama_model
        self.base_url = settings.ollama_base_url.rstrip("/")
        self._llm = ChatOllama(
            model=settings.ollama_model,
            base_url=self.base_url,
            temperature=settings.ollama_temperature,
        )

    def invoke(self, system_prompt: str, user_prompt: str) -> str:
        prompt = ChatPromptTemplate.from_messages(
            [
                ("system", "{system_prompt}"),
                ("human", "{user_prompt}"),
            ]
        )
        chain = prompt | self._llm
        try:
            response = chain.invoke(
                {"system_prompt": system_prompt, "user_prompt": user_prompt}
            )
        except Exception as exc:
            raise OllamaUnavailableError(
                f"Could not reach Ollama at {self.base_url} for model '{self.model_name}'. "
                f"Ensure Ollama is running and the model is pulled "
                f"(`ollama pull {self.model_name}`). Details: {exc}"
            ) from exc
        content = getattr(response, "content", response)
        return strip_thinking_tags(str(content))


def strip_thinking_tags(text: str) -> str:
    """Remove Qwen3 / reasoning `<think>...</think>` blocks from model output."""
    return THINK_BLOCK_RE.sub("", text).strip()


def extract_json_object(raw_text: str) -> dict | None:
    """Best-effort extraction of a JSON object from raw LLM output."""
    cleaned = strip_thinking_tags(raw_text)
    fence_match = CODE_FENCE_RE.search(cleaned)
    if fence_match:
        cleaned = fence_match.group(1).strip()

    try:
        parsed = json.loads(cleaned)
        return parsed if isinstance(parsed, dict) else None
    except json.JSONDecodeError:
        pass

    start = cleaned.find("{")
    end = cleaned.rfind("}")
    if start != -1 and end > start:
        try:
            parsed = json.loads(cleaned[start : end + 1])
            return parsed if isinstance(parsed, dict) else None
        except json.JSONDecodeError:
            return None
    return None


def check_ollama_reachable(base_url: str, timeout: float = 1.5) -> bool:
    """Return True if Ollama responds to GET /api/tags within timeout."""
    url = f"{base_url.rstrip('/')}/api/tags"
    try:
        response = httpx.get(url, timeout=timeout)
        return response.status_code == 200
    except Exception:
        return False
