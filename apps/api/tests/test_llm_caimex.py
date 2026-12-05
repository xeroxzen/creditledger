import json
from types import SimpleNamespace
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from httpx import AsyncClient
from openai import APIStatusError, RateLimitError

from config import Settings
from llm import get_llm_provider
from llm.base import LLMProviderError, LLMQuotaExhaustedError, LLMRateLimitError
from llm.caimex import CaimexProvider, CallUsage
from llm.mock import MockProvider
from main import app


def _make_settings(**overrides: str) -> Settings:
    defaults = {
        "caimex_base_url": "https://api.caimex.ai/v1",
        "caimex_api_key": "test-key",
        "caimex_extract_model": "gemini-3.6-flash",
        "caimex_audio_model": "qwen3-omni-30b-a3b-instruct",
        "caimex_fallback_models": "gemini-3.5-flash-lite,gpt-4o-transcribe",
        "caimex_stt_model": "languages-lab-stt-large-1.3",
    }
    defaults.update(overrides)
    return Settings(**defaults)


def _chat_completion_response(payload: dict) -> SimpleNamespace:
    return SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))]
    )


@pytest.mark.asyncio
async def test_caimex_extract_sends_json_object_with_schema_prompt_and_fallback_models() -> None:
    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(
        return_value=_chat_completion_response(
            {
                "transactions": [
                    {
                        "type": "sale",
                        "item": "tomatoes",
                        "quantity": None,
                        "amount": 12.0,
                        "currency": "USD",
                        "counterparty": None,
                        "confidence": 0.95,
                    }
                ],
                "clarifying_question": None,
                "language": "sn",
            }
        )
    )

    provider = CaimexProvider(_make_settings(), client=mock_client)
    res = await provider.extract("ndatengesa madomasi $12")

    assert len(res.transactions) == 1
    assert res.transactions[0].item == "tomatoes"
    call_kwargs = mock_client.chat.completions.create.call_args.kwargs
    assert call_kwargs["model"] == "gemini-3.6-flash"
    assert call_kwargs["response_format"] == {"type": "json_object"}
    system_msgs = [m for m in call_kwargs["messages"] if m["role"] == "system"]
    assert len(system_msgs) == 1
    assert "Creditledger" in system_msgs[0]["content"]
    assert '"transactions"' in system_msgs[0]["content"]
    assert call_kwargs["extra_body"] == {
        "fallback_models": ["gemini-3.5-flash-lite", "gpt-4o-transcribe"]
    }


@pytest.mark.asyncio
async def test_caimex_extract_audio_direct_and_stt_fallback() -> None:
    expected_payload = {
        "transactions": [
            {
                "type": "sale",
                "item": "tomatoes",
                "quantity": None,
                "amount": 12.0,
                "currency": "USD",
                "counterparty": None,
                "confidence": 0.94,
            }
        ],
        "clarifying_question": None,
        "language": "sn",
    }

    # Path 1: Audio-direct succeeds
    direct_client = MagicMock()
    direct_client.chat.completions.create = AsyncMock(
        return_value=_chat_completion_response(expected_payload)
    )
    provider = CaimexProvider(_make_settings(), client=direct_client)
    direct_res = await provider.extract_audio(b"fake-ogg-audio", "audio/ogg")
    assert direct_res.path_used == "audio_direct"
    assert direct_res.extraction.transactions[0].item == "tomatoes"
    assert (
        direct_client.chat.completions.create.call_args.kwargs["model"]
        == "qwen3-omni-30b-a3b-instruct"
    )
    audio_messages = direct_client.chat.completions.create.call_args.kwargs["messages"]
    assert [m["role"] for m in audio_messages] == ["system", "user"]
    assert '"transactions"' in audio_messages[0]["content"]

    # Path 2: Audio-direct fails -> falls back to languages-lab-stt-large-1.3 -> extract(text)
    fallback_client = MagicMock()
    fallback_client.chat.completions.create = AsyncMock(
        side_effect=[
            RuntimeError("audio model unavailable"),
            _chat_completion_response(expected_payload),
        ]
    )
    fallback_client.audio.transcriptions.create = AsyncMock(
        return_value=SimpleNamespace(text="ndatengesa madomasi $12")
    )
    fb_provider = CaimexProvider(_make_settings(), client=fallback_client)
    fb_res = await fb_provider.extract_audio(b"fake-ogg-audio", "audio/ogg")

    assert fb_res.path_used == "stt_fallback"
    assert fb_res.transcript == "ndatengesa madomasi $12"
    assert fb_res.extraction.transactions[0].item == "tomatoes"
    assert (
        fallback_client.audio.transcriptions.create.call_args.kwargs["model"]
        == "languages-lab-stt-large-1.3"
    )


@pytest.mark.asyncio
async def test_caimex_translate_calls_translations_endpoint() -> None:
    provider = CaimexProvider(_make_settings(), client=MagicMock())

    mock_resp = MagicMock()
    mock_resp.raise_for_status = MagicMock()
    mock_resp.json.return_value = {"translated_text": "Ndatengesa madomasi $12"}

    with patch("llm.caimex.httpx.AsyncClient") as mock_http_cls:
        mock_http = AsyncMock()
        mock_http.post.return_value = mock_resp
        mock_http_cls.return_value.__aenter__.return_value = mock_http

        translated = await provider.translate("Sold tomatoes $12", target="sn")
        assert translated == "Ndatengesa madomasi $12"
        post_args = mock_http.post.call_args
        assert post_args.args[0] == "https://api.caimex.ai/v1/translations"
        assert post_args.kwargs["json"] == {
            "text": "Sold tomatoes $12",
            "target_language": "sn",
        }


@pytest.mark.asyncio
async def test_caimex_moderate_and_402_429_handling() -> None:
    req = httpx.Request("POST", "https://api.caimex.ai/v1/chat/completions")

    # Moderation flagged
    mod_client = MagicMock()
    mod_client.moderations.create = AsyncMock(
        return_value=SimpleNamespace(
            results=[SimpleNamespace(flagged=True, categories={"harassment": True})]
        )
    )
    mod_provider = CaimexProvider(_make_settings(), client=mod_client)
    mod_res = await mod_provider.moderate("abusive text")
    assert mod_res.flagged is True
    assert "harassment" in mod_res.categories

    # HTTP 402 budget exhausted
    err_402 = APIStatusError(
        "Budget exhausted", response=httpx.Response(402, request=req), body=None
    )
    client_402 = MagicMock()
    client_402.chat.completions.create = AsyncMock(side_effect=err_402)
    with pytest.raises(LLMQuotaExhaustedError):
        await CaimexProvider(_make_settings(), client=client_402).extract("sold bread $2")

    # HTTP 429 rate limit
    err_429 = RateLimitError(
        "Rate limit exceeded", response=httpx.Response(429, request=req), body=None
    )
    client_429 = MagicMock()
    client_429.chat.completions.create = AsyncMock(side_effect=err_429)
    with pytest.raises(LLMRateLimitError):
        await CaimexProvider(_make_settings(), client=client_429).extract("sold bread $2")


@pytest.mark.asyncio
async def test_webchat_moderation_blocks_and_graceful_402_reply(
    client: AsyncClient, demo_phone: str
) -> None:
    # 1. Moderation blocks flagged inbound message
    r_mod = await client.post(
        "/channels/webchat",
        json={"phone": demo_phone, "text": "hate speech test message"},
    )
    assert r_mod.status_code == 200
    assert r_mod.json()["blocked_for_safety"] is True
    assert "moderation" in r_mod.json()["reply"].lower()

    # 2. HTTP 402 surfaces clear user-facing message instead of 500
    class QuotaErrorProvider(MockProvider):
        async def extract(self, text: str):
            raise LLMQuotaExhaustedError("402 Payment Required")

    app.dependency_overrides[get_llm_provider] = lambda: QuotaErrorProvider()
    r_402 = await client.post(
        "/channels/webchat",
        json={"phone": demo_phone, "text": "sold tomatoes $10"},
    )
    assert r_402.status_code == 200
    assert "402" in r_402.json()["reply"]
    assert "budget" in r_402.json()["reply"].lower()


def _raw_completion(content: str) -> SimpleNamespace:
    return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=content))])


@pytest.mark.asyncio
async def test_caimex_extract_accepts_markdown_fenced_json() -> None:
    payload = {"transactions": [], "clarifying_question": "How much?", "language": "en"}
    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(
        return_value=_raw_completion("```json\n" + json.dumps(payload) + "\n```")
    )
    provider = CaimexProvider(_make_settings(), client=mock_client)

    res = await provider.extract("sold something")

    assert res.clarifying_question == "How much?"


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "content",
    ["The extracted information is: sold tomatoes 5 usd.", '[{"type": "sale"}]'],
)
async def test_caimex_extract_raises_provider_error_on_bad_output(content: str) -> None:
    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(return_value=_raw_completion(content))
    provider = CaimexProvider(_make_settings(), client=mock_client)

    with pytest.raises(LLMProviderError):
        await provider.extract("sold tomatoes 5 usd")


@pytest.mark.asyncio
async def test_webchat_graceful_reply_when_llm_returns_prose(
    client: AsyncClient, demo_phone: str
) -> None:
    class ProseProvider(MockProvider):
        async def extract(self, text: str):
            raise LLMProviderError("chat.completions.create returned non-JSON content")

    app.dependency_overrides[get_llm_provider] = lambda: ProseProvider()
    r = await client.post(
        "/channels/webchat",
        json={"phone": demo_phone, "text": "sold tomatoes $10"},
    )
    assert r.status_code == 200
    assert r.json()["reply"] == LLMProviderError.user_message


@pytest.mark.asyncio
async def test_caimex_complete_reports_usage_for_served_model_only_when_subscribed() -> None:
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))],
        usage=SimpleNamespace(prompt_tokens=216, completion_tokens=171),
        model="gemini-3.6-flash",
        model_extra={"caimex_routing": {"served_model": "gemini-3.5-flash-lite"}},
    )
    mock_client = MagicMock()
    mock_client.chat.completions.create = AsyncMock(return_value=response)
    provider = CaimexProvider(_make_settings(), client=mock_client)

    await provider.complete([{"role": "user", "content": "hi"}])

    calls: list[CallUsage] = []
    provider.on_usage = calls.append
    await provider.complete([{"role": "user", "content": "hi"}])

    assert calls == [
        CallUsage(model="gemini-3.5-flash-lite", prompt_tokens=216, completion_tokens=171)
    ]
