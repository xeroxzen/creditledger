import json
from typing import Any

import httpx

from config import Settings
from llm.base import LLMProvider


class CaimexProvider(LLMProvider):
    """OpenAI-compatible client for CAIMEX chat completions and speech-to-text."""

    def __init__(self, settings: Settings) -> None:
        self.base_url = settings.caimex_base_url.rstrip("/")
        self.api_key = settings.caimex_api_key
        self.model = settings.caimex_model
        self.stt_model = settings.caimex_stt_model

    def _headers(self) -> dict[str, str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    async def complete(
        self,
        messages: list[dict[str, str]],
        json_schema: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "temperature": 0.1,
        }
        if json_schema is not None:
            payload["response_format"] = {
                "type": "json_schema",
                "json_schema": {
                    "name": json_schema.get("title", "structured_response"),
                    "strict": True,
                    "schema": json_schema,
                },
            }

        async with httpx.AsyncClient(timeout=30.0) as client:
            resp = await client.post(
                f"{self.base_url}/chat/completions",
                headers=self._headers(),
                json=payload,
            )
            resp.raise_for_status()
            data = resp.json()

        content = data["choices"][0]["message"]["content"]
        if isinstance(content, dict):
            return content
        return json.loads(content)

    async def transcribe(self, audio_bytes: bytes, content_type: str = "audio/ogg") -> str:
        ext = "ogg" if "ogg" in content_type else "mp3"
        headers: dict[str, str] = {}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"

        async with httpx.AsyncClient(timeout=45.0) as client:
            resp = await client.post(
                f"{self.base_url}/audio/transcriptions",
                headers=headers,
                data={"model": self.stt_model},
                files={"file": (f"voice.{ext}", audio_bytes, content_type)},
            )
            resp.raise_for_status()
            data = resp.json()
        return str(data.get("text", "")).strip()
