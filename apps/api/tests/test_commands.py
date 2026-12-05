import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Message, Trader, Transaction


@pytest.mark.asyncio
async def test_commands_undo_today_week_help_and_delete(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    # Record a sale
    r_sale = await client.post(
        "/channels/webchat",
        json={"phone": demo_phone, "text": "ndatengesa madomasi $12"},
    )
    trader_id = r_sale.json()["trader_id"]

    # today
    r_today = await client.post("/channels/webchat", json={"phone": demo_phone, "text": "nhasi"})
    assert "$12.00" in r_today.json()["reply"]

    # week
    r_week = await client.post("/channels/webchat", json={"phone": demo_phone, "text": "week"})
    assert "Weekly Insights:" in r_week.json()["reply"]

    # help
    r_help = await client.post("/channels/webchat", json={"phone": demo_phone, "text": "usizo"})
    assert "Bhuku" in r_help.json()["reply"]

    # undo
    r_undo = await client.post("/channels/webchat", json={"phone": demo_phone, "text": "dzosa"})
    assert "Undone:" in r_undo.json()["reply"]

    txs_after_undo = (
        (await db_session.execute(select(Transaction).where(Transaction.trader_id == trader_id)))
        .scalars()
        .all()
    )
    assert txs_after_undo == []

    # delete my data really deletes everything
    r_del = await client.post(
        "/channels/webchat", json={"phone": demo_phone, "text": "delete my data"}
    )
    assert "permanently deleted" in r_del.json()["reply"].lower()

    assert (await db_session.execute(select(Trader))).scalars().all() == []
    assert (await db_session.execute(select(Message))).scalars().all() == []
    assert (await db_session.execute(select(Transaction))).scalars().all() == []
