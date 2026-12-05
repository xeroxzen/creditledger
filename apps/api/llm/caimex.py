import base64
import json
import logging
from typing import Any, Literal

import httpx
from openai import APIStatusError, AsyncOpenAI, RateLimitError

from config import Settings
from llm.base import (
    AudioExtractionResult,
    LLMProvider,
    LLMQuotaExhaustedError,
    LLMRateLimitError,
    ModerationResult,
)
from prompts import load_prompt
from schemas import ExtractionResult
from services.safety import fence_user_data

logger = logging.getLogger("creditledger.llm.caimex")


def _audio_format_from_mime(content_type: str) -> str:
    lower = content_type.lower()
    if "wav" in lower:
        return "wav"
    if "mp3" in lower or "mpeg" in lower:
        return "mp3"
    if "mp4" in lower or "m4a" in lower:
        return "m4a"
    if "webm" in lower:
        return "webm"
    return "ogg"


def _handle_api_error(exc: Exception, operation: str) -> None:
    if isinstance(exc, RateLimitError):
        logger.warning("CAIMEX rate limit (429) during %s: %s", operation, exc)
        raise LLMRateLimitError(str(exc)) from exc
    if isinstance(exc, APIStatusError):
        if exc.status_code == 402:
            logger.error("CAIMEX budget exhausted (402) during %s: %s", operation, exc)
            raise LLMQuotaExhaustedError(str(exc)) from exc
        if exc.status_code == 429:
            logger.warning("CAIMEX rate limit (429) during %s: %s", operation, exc)
            raise LLMRateLimitError(str(exc)) from exc
    if isinstance(exc, httpx.HTTPStatusError):
        if exc.response.status_code == 402:
            logger.error("CAIMEX budget exhausted (402) during %s: %s", operation, exc)
            raise LLMQuotaExhaustedError(str(exc)) from exc
        if exc.response.status_code == 429:
            logger.warning("CAIMEX rate limit (429) during %s: %s", operation, exc)
            raise LLMRateLimitError(str(exc)) from exc


class CaimexProvider(LLMProvider):
    """OpenAI-compatible CAIMEX client using the official openai Python SDK."""

    def __init__(self, settings: Settings, client: AsyncOpenAI | None = None) -> None:
        self.base_url = settings.caimex_base_url.rstrip("/")
        self.api_key = settings.caimex_api_key
        self.extract_model = settings.caimex_extract_model
        self.audio_model = settings.caimex_audio_model
        self.stt_model = settings.caimex_stt_model or "auto-stt"
        self.fallback_models = settings.caimex_fallback_model_list
        self.client = client or AsyncOpenAI(
            base_url=self.base_url,
            api_key=self.api_key or "missing-key",
            timeout=30.0,
        )

    def _extra_body(self) -> dict[str, Any] | None:
        if self.fallback_models:
            return {"fallback_models": self.fallback_models}
        return None

    async def complete(
        self,
        messages: list[dict[str, str]],
        json_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        kwargs: dict[str, Any] = {
            "model": self.extract_model,
            "messages": messages,
            "temperature": 0.1,
        }
        if json_schema is not None:
            kwargs["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": json_schema.get("title", "structured_response"),
                    "strict": True,
                    "schema": json_schema,
                },
            }
        extra = self._extra_body()
        if extra:
            kwargs["extra_body"] = extra

        try:
            response = await self.client.chat.completions.create(**kwargs)
        except Exception as exc:
            _handle_api_error(exc, "chat.completions.create")
            raise

        content = response.choices[0].message.content or "{}"
        if isinstance(content, dict):
            return content
        return json.loads(content)

    async def extract(self, text: str) -> ExtractionResult:
        system_prompt = load_prompt("extract_transactions", "v1")
        raw = await self.complete(
            messages=[
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": fence_user_data(text)},
            ],
            json_schema=ExtractionResult.model_json_schema(),
        )
        return ExtractionResult.model_validate(raw)

    async def extract_audio(
        self, audio_bytes: bytes, content_type: str = "audio/ogg"
    ) -> AudioExtractionResult:
        """Send voice note directly to CAIMEX_AUDIO_MODEL; fall back to auto-stt -> extract."""
        system_prompt = load_prompt("extract_transactions", "v1")
        audio_b64 = base64.b64encode(audio_bytes).decode("ascii")
        audio_fmt = _audio_format_from_mime(content_type)
        schema = ExtractionResult.model_json_schema()

        kwargs: dict[str, Any] = {
            "model": self.audio_model,
            "temperature": 0.1,
            "messages": [
                {"role": "system", "content": system_prompt},
                {
                    "role": "user",
                    "content": [
                        {
                            "type": "text",
                            "text": (
                                "Listen to this informal trader's voice note (English, Shona, "
                                "Ndebele, or mixed) and extract structured transactions as JSON."
                            ),
                        },
                        {
                            "type": "input_audio",
                            "input_audio": {
                                "data": audio_b64,
                                "format": audio_fmt,
                            },
                        },
                    ],
                },
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {
                    "name": "ExtractionResult",
                    "strict": True,
                    "schema": schema,
                },
            },
        }
        extra = self._extra_body()
        if extra:
            kwargs["extra_body"] = extra

        try:
            response = await self.client.chat.completions.create(**kwargs)
            content = response.choices[0].message.content or "{}"
            parsed = (
                ExtractionResult.model_validate(content)
                if isinstance(content, dict)
                else ExtractionResult.model_validate_json(content)
            )
            summary = ", ".join(
                f"{tx.type} {tx.item} {tx.currency} {tx.amount}" for tx in parsed.transactions
            )
            return AudioExtractionResult(
                extraction=parsed,
                transcript=summary or "[voice note]",
                path_used="audio_direct",
            )
        except (LLMQuotaExhaustedError, LLMRateLimitError):
            raise
        except Exception as exc:
            _handle_api_error(exc, "extract_audio.direct")
            logger.warning(
                "Audio-direct extraction via %s failed (%s); falling back to %s -> extract",
                self.audio_model,
                exc,
                self.stt_model,
            )

        # Fallback: POST /v1/audio/transcriptions (model=auto-stt) -> extract(text)
        transcript = await self.transcribe(audio_bytes, content_type=content_type)
        extraction = await self.extract(transcript)
        return AudioExtractionResult(
            extraction=extraction,
            transcript=transcript,
            path_used="stt_fallback",
        )

    async def transcribe(self, audio_bytes: bytes, content_type: str = "audio/ogg") -> str:
        ext = _audio_format_from_mime(content_type)
        try:
            result = await self.client.audio.transcriptions.create(
                model=self.stt_model,
                file=(f"voice.{ext}", audio_bytes, content_type),
            )
        except Exception as exc:
            _handle_api_error(exc, "audio.transcriptions.create")
            raise
        return str(getattr(result, "text", "")).strip()

    async def translate(self, text: str, target: Literal["en", "sn", "nd"]) -> str:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        try:
            async with httpx.AsyncClient(timeout=20.0) as http:
                resp = await http.post(
                    f"{self.base_url}/translations",
                    headers=headers,
                    json={"text": text, "target_language": target},
                )
                resp.raise_for_status()
                data = resp.json()
        except Exception as exc:
            _handle_api_error(exc, "translations")
            raise

        return str(data.get("translated_text") or data.get("text") or text).strip()

    async def moderate(self, text: str) -> ModerationResult:
        try:
            resp = await self.client.moderations.create(input=text)
        except Exception as exc:
            _handle_api_error(exc, "moderations.create")
            raise

        if not resp.results:
            return ModerationResult(flagged=False)

        first = resp.results[0]
        flagged = bool(first.flagged)
        categories: list[str] = []
        cats_obj = getattr(first, "categories", None)
        if cats_obj is not None:
            cats_dict = cats_obj.model_dump() if hasattr(cats_obj, "model_dump") else dict(cats_obj)
            categories = [k for k, v in cats_dict.items() if v]

        reason = f"Flagged for: {', '.join(categories)}" if flagged and categories else None
        return ModerationResult(flagged=flagged, categories=categories, reason=reason)
