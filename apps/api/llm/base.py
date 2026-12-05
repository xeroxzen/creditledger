from abc import ABC, abstractmethod
from typing import Any


class LLMProvider(ABC):
    """Abstract interface for all LLM and speech-to-text providers."""

    @abstractmethod
    async def complete(
        self,
        messages: list[dict[str, str]],
        json_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run a chat completion and return structured JSON output."""

    @abstractmethod
    async def transcribe(self, audio_bytes: bytes, content_type: str = "audio/ogg") -> str:
        """Transcribe voice note audio bytes in memory (never persisted to disk)."""
