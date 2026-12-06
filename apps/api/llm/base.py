from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Literal

from schemas import ExtractionResult


class LLMProviderError(Exception):
    """Base error for LLM provider failures."""

    user_message: str = "Sorry, Creditledger had trouble processing that message. Please try again."


class LLMQuotaExhaustedError(LLMProviderError):
    """Raised on HTTP 402 when the CAIMEX account budget/credits are exhausted."""

    user_message: str = (
        "Creditledger's AI service budget is temporarily exhausted (HTTP 402). "
        "Please try again later or notify the Creditledger team."
    )


class LLMRateLimitError(LLMProviderError):
    """Raised on HTTP 429 when CAIMEX rate limits requests."""

    user_message: str = (
        "Creditledger is receiving a lot of messages right now (HTTP 429). "
        "Please wait a few seconds and send your message again."
    )


@dataclass
class ModerationResult:
    flagged: bool = False
    categories: list[str] = field(default_factory=list)
    reason: str | None = None


@dataclass
class AudioExtractionResult:
    extraction: ExtractionResult
    transcript: str
    path_used: Literal["audio_direct", "stt_fallback"]


class LLMProvider(ABC):
    """Abstract interface for all LLM, audio, translation, and moderation providers."""

    @abstractmethod
    async def complete(
        self,
        messages: list[dict[str, str]],
        json_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Run a chat completion and return structured JSON output."""

    @abstractmethod
    async def extract(self, text: str, earlier_text: str | None = None) -> ExtractionResult:
        """Extract structured ledger transactions from a trader's text message.

        `earlier_text` is set only when `text` answers a clarifying question: it is the
        trader's earlier unclear message, and the two are read together as one message.
        """

    @abstractmethod
    async def extract_audio(
        self, audio_bytes: bytes, content_type: str = "audio/ogg"
    ) -> AudioExtractionResult:
        """Extract structured transactions directly from voice note bytes, with STT fallback."""

    @abstractmethod
    async def extract_audio_direct(
        self, audio_bytes: bytes, content_type: str = "audio/ogg"
    ) -> ExtractionResult:
        """Extract transactions straight from audio with no STT fallback (eval isolation)."""

    @abstractmethod
    async def transcribe(
        self, audio_bytes: bytes, content_type: str = "audio/ogg", model: str | None = None
    ) -> str:
        """Transcribe voice note audio bytes in memory (never persisted to disk)."""

    @abstractmethod
    async def translate(self, text: str, target: Literal["en", "sn", "nd"]) -> str:
        """Translate text into English (en), Shona (sn), or Ndebele (nd)."""

    @abstractmethod
    async def moderate(self, text: str) -> ModerationResult:
        """Run content moderation on an inbound message before processing."""
