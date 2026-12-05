import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_webchat_shona_sale_appears_on_dashboard(
    client: AsyncClient, demo_phone: str
) -> None:
    resp = await client.post(
        "/channels/webchat",
        json={"phone": demo_phone, "text": "ndatengesa madomasi $12"},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert "tomatoes" in data["reply"].lower()
    assert "$12.00" in data["reply"]
    assert len(data["recorded_transaction_ids"]) == 1

    trader_id = data["trader_id"]
    tx_resp = await client.get(f"/api/traders/{trader_id}/transactions")
    assert tx_resp.status_code == 200
    txs = tx_resp.json()
    assert len(txs) == 1
    assert txs[0]["tx_type"] == "sale"
    assert txs[0]["item"] == "tomatoes"
    assert float(txs[0]["amount"]) == 12.0
    assert txs[0]["currency"] == "USD"


@pytest.mark.asyncio
async def test_webchat_voice_note_transcription(client: AsyncClient, demo_phone: str) -> None:
    resp = await client.post(
        "/channels/webchat/voice",
        data={"phone": demo_phone, "consent_accepted": "true"},
        files={"audio": ("voice.ogg", b"shona-fake-audio-bytes", "audio/ogg")},
    )
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["recorded_transaction_ids"]) == 1
    assert "tomatoes" in data["reply"].lower()


@pytest.mark.asyncio
@pytest.mark.usefixtures("whatsapp_sessions")
async def test_whatsapp_twilio_webhook_flow(client: AsyncClient) -> None:
    phone = "whatsapp:+263772222333"
    # First message triggers opt-in consent
    r1 = await client.post(
        "/channels/whatsapp/webhook",
        data={"From": phone, "Body": "ndatengesa madomasi $12", "ProfileName": "Tatenda"},
    )
    assert r1.status_code == 200
    assert r1.headers["content-type"].startswith("application/xml")
    assert "<Message>" in r1.text

    # Opt in
    r2 = await client.post(
        "/channels/whatsapp/webhook",
        data={"From": phone, "Body": "YES"},
    )
    assert r2.status_code == 200
    assert "opted in" in r2.text.lower()

    # Record sale
    r3 = await client.post(
        "/channels/whatsapp/webhook",
        data={"From": phone, "Body": "bought stock $30 from Mbare"},
    )
    assert r3.status_code == 200
    assert "Recorded:" in r3.text
    assert "$30.00" in r3.text
