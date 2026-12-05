import asyncio
from collections.abc import Iterator

import httpx
import pytest
from httpx import AsyncClient

import channels.whatsapp_twilio as wa
from config import get_settings
from llm import get_llm_provider
from llm.mock import MockProvider
from main import app

PHONE = "whatsapp:+263772222333"
TOKEN = "test-auth-token"
WEBHOOK_URL = "http://localhost:8000/channels/whatsapp/webhook"

pytestmark = pytest.mark.usefixtures("whatsapp_sessions")


@pytest.fixture
def twilio_env(monkeypatch: pytest.MonkeyPatch) -> Iterator[pytest.MonkeyPatch]:
    monkeypatch.setenv("TWILIO_ACCOUNT_SID", "ACtest")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", TOKEN)
    get_settings.cache_clear()
    yield monkeypatch
    monkeypatch.undo()
    get_settings.cache_clear()


async def _post(
    client: AsyncClient, form: dict[str, str], signature: str | None = None
) -> httpx.Response:
    headers = {"X-Twilio-Signature": signature} if signature is not None else {}
    return await client.post("/channels/whatsapp/webhook", data=form, headers=headers)


def _signed(form: dict[str, str]) -> str:
    return wa.twilio_signature(TOKEN, WEBHOOK_URL, form.items())


def test_signature_matches_twilio_reference_example() -> None:
    # The worked example from Twilio's webhook security documentation.
    params = {
        "CallSid": "CA1234567890ABCDE",
        "Caller": "+12349013030",
        "Digits": "1234",
        "From": "+12349013030",
        "To": "+18005551212",
    }
    url = "https://mycompany.com/myapp.php?foo=1&bar=2"
    assert wa.twilio_signature("12345", url, params.items()) == "0/KCTR6DLpKmkAf8muzZqo1nDgQ="


async def test_valid_signature_is_accepted(client: AsyncClient, twilio_env: object) -> None:
    form = {"From": PHONE, "Body": "help"}
    resp = await _post(client, form, _signed(form))
    assert resp.status_code == 200
    assert "<Message>" in resp.text


@pytest.mark.parametrize("signature", [None, "", "bm90LXRoZS1zaWduYXR1cmU="])
async def test_missing_or_wrong_signature_is_rejected(
    client: AsyncClient, twilio_env: object, signature: str | None
) -> None:
    resp = await _post(client, {"From": PHONE, "Body": "help"}, signature)
    assert resp.status_code == 403


async def test_tampered_body_is_rejected(client: AsyncClient, twilio_env: object) -> None:
    signature = _signed({"From": PHONE, "Body": "sold tomatoes $12"})
    resp = await _post(client, {"From": PHONE, "Body": "sold tomatoes $1200"}, signature)
    assert resp.status_code == 403


async def test_unsigned_webhook_refused_in_production_without_token(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APP_ENV", "production")
    monkeypatch.setenv("TWILIO_AUTH_TOKEN", "")
    get_settings.cache_clear()
    try:
        assert (await _post(client, {"From": PHONE, "Body": "help"})).status_code == 403
    finally:
        monkeypatch.undo()
        get_settings.cache_clear()


async def test_voice_note_is_downloaded_and_recorded(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    fetched: list[str] = []

    async def fake_fetch(url: str) -> bytes:
        fetched.append(url)
        return b"shona-fake-audio-bytes"

    monkeypatch.setattr(wa, "fetch_twilio_media", fake_fetch)
    media_url = "https://api.twilio.com/2010-04-01/Accounts/AC1/Messages/MM1/Media/ME1"
    await _post(client, {"From": PHONE, "Body": "yes"})
    resp = await _post(
        client,
        {
            "From": PHONE,
            "NumMedia": "1",
            "MediaUrl0": media_url,
            "MediaContentType0": "audio/ogg",
        },
    )
    assert fetched == [media_url]
    assert "Recorded:" in resp.text
    assert "tomatoes" in resp.text


async def test_media_download_sends_twilio_credentials(
    twilio_env: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(200, content=b"audio")

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        wa.httpx,
        "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )
    url = "https://api.twilio.com/2010-04-01/Accounts/ACtest/Messages/MM1/Media/ME1"
    assert await wa.fetch_twilio_media(url) == b"audio"
    expected = httpx.BasicAuth("ACtest", TOKEN).auth_flow(httpx.Request("GET", url))
    assert seen[0].headers["Authorization"] == next(expected).headers["Authorization"]


@pytest.mark.parametrize(
    "url",
    [
        "https://evil.example/media.ogg",
        "http://api.twilio.com/media.ogg",
        "https://api.twilio.com.evil.example/media.ogg",
    ],
)
async def test_media_is_only_fetched_from_twilio(url: str) -> None:
    with pytest.raises(ValueError):
        await wa.fetch_twilio_media(url)


class SlowProvider(MockProvider):
    async def extract(self, text: str):  # type: ignore[no-untyped-def]
        await asyncio.sleep(0.2)
        return await super().extract(text)


async def test_slow_reply_is_sent_through_the_rest_api(
    client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    sent: list[tuple[str, str]] = []

    async def fake_send(to: str, body: str) -> None:
        sent.append((to, body))

    monkeypatch.setattr(wa, "send_whatsapp", fake_send)
    monkeypatch.setattr(wa, "REPLY_BUDGET_SECONDS", 0.05)
    await _post(client, {"From": PHONE, "Body": "yes"})

    app.dependency_overrides[get_llm_provider] = lambda: SlowProvider()
    resp = await _post(client, {"From": PHONE, "Body": "sold tomatoes $12"})
    assert resp.status_code == 200
    assert "<Message>" not in resp.text
    assert sent == []

    await asyncio.gather(*wa._late_replies)
    assert len(sent) == 1
    assert sent[0][0] == PHONE
    assert "Recorded:" in sent[0][1]


class BrokenProvider(MockProvider):
    async def extract(self, text: str):  # type: ignore[no-untyped-def]
        raise RuntimeError("model fell over")


async def test_internal_error_still_gets_a_reply(client: AsyncClient) -> None:
    await _post(client, {"From": PHONE, "Body": "yes"})
    app.dependency_overrides[get_llm_provider] = lambda: BrokenProvider()
    resp = await _post(client, {"From": PHONE, "Body": "sold tomatoes $12"})
    assert resp.status_code == 200
    assert "something went wrong" in resp.text


async def test_rest_send_posts_to_twilio(
    twilio_env: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(request)
        return httpx.Response(201, json={"sid": "SM1"})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(
        wa.httpx,
        "AsyncClient",
        lambda **kw: real_client(transport=httpx.MockTransport(handler), **kw),
    )
    await wa.send_whatsapp(PHONE, "hello & welcome")
    assert str(seen[0].url) == "https://api.twilio.com/2010-04-01/Accounts/ACtest/Messages.json"
    body = seen[0].content.decode()
    assert "To=whatsapp%3A%2B263772222333" in body
    assert "Body=hello+%26+welcome" in body


async def test_reply_text_is_xml_escaped(client: AsyncClient) -> None:
    await _post(client, {"From": PHONE, "Body": "yes"})
    resp = await _post(client, {"From": PHONE, "Body": "sold <b>rice</b> & beans $3"})
    assert "<b>" not in resp.text.split("<Message>", 1)[1]


async def test_rate_limit_is_per_phone(client: AsyncClient) -> None:
    await _post(client, {"From": PHONE, "Body": "yes"})
    for _ in range(14):
        assert "too fast" not in (await _post(client, {"From": PHONE, "Body": "today"})).text

    blocked = await _post(client, {"From": PHONE, "Body": "sold tomatoes $12"})
    assert "too fast" in blocked.text

    other = "whatsapp:+263771999888"
    assert "too fast" not in (await _post(client, {"From": other, "Body": "help"})).text
