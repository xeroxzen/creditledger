"""The public demo shares one trader between every visitor. Its imported history must
survive whatever a visitor sends or calls."""

from collections.abc import Iterator
from datetime import UTC, datetime
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from models import Trader, Transaction


async def _send(client: AsyncClient, phone: str, text: str) -> dict:
    resp = await client.post(
        "/channels/webchat", json={"phone": phone, "text": text, "consent_accepted": True}
    )
    assert resp.status_code == 200
    return resp.json()


async def _seed_entry(client: AsyncClient, db_session: AsyncSession, phone: str) -> Transaction:
    """An imported entry, as the seed script writes it: no source message."""
    await _send(client, phone, "sold onions $5")
    trader = (await db_session.execute(select(Trader))).scalar_one()
    tx = Transaction(
        trader_id=trader.id,
        tx_type="sale",
        item="bread",
        amount=Decimal("3.00"),
        currency="USD",
        occurred_at=datetime(2026, 11, 1, tzinfo=UTC),
        created_at=datetime(2099, 1, 1, tzinfo=UTC),
    )
    db_session.add(tx)
    await db_session.commit()
    assert tx.source_message_id is None
    return tx


@pytest.fixture
def production(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    monkeypatch.setenv("APP_ENV", "production")
    get_settings.cache_clear()
    yield
    monkeypatch.undo()
    get_settings.cache_clear()


async def test_imported_entries_cannot_be_edited_or_deleted(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    seeded = await _seed_entry(client, db_session, demo_phone)

    assert (
        await client.patch(f"/api/transactions/{seeded.id}", json={"item": "x"})
    ).status_code == 403
    assert (await client.delete(f"/api/transactions/{seeded.id}")).status_code == 403
    await db_session.refresh(seeded)
    assert seeded.item == "bread"


async def test_chat_entries_can_still_be_edited_and_deleted(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    sent = await _send(client, demo_phone, "sold onions $5")
    tx_id = sent["recorded_transaction_ids"][0]

    edited = await client.patch(f"/api/transactions/{tx_id}", json={"item": "red onions"})
    assert edited.status_code == 200
    assert edited.json()["item"] == "red onions"
    assert (await client.delete(f"/api/transactions/{tx_id}")).status_code == 204


async def test_undo_never_reaches_imported_entries(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    # The seeded entry has the newest created_at, so a plain "latest entry" undo would take it.
    seeded = await _seed_entry(client, db_session, demo_phone)

    assert "onions" in (await _send(client, demo_phone, "undo"))["reply"]
    assert "No recent transaction" in (await _send(client, demo_phone, "undo"))["reply"]

    remaining = (await db_session.execute(select(Transaction))).scalars().all()
    assert [tx.id for tx in remaining] == [seeded.id]


@pytest.mark.usefixtures("production")
async def test_webchat_cannot_delete_data_in_production(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    await _send(client, demo_phone, "sold onions $5")

    refused = await _send(client, demo_phone, "delete my data")
    assert "live demo can't delete data" in refused["reply"]
    await _send(client, demo_phone, "yes")

    assert len((await db_session.execute(select(Trader))).scalars().all()) == 1
    assert len((await db_session.execute(select(Transaction))).scalars().all()) == 1
