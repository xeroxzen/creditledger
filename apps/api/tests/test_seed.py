from datetime import UTC, datetime, time, timedelta
from decimal import Decimal

import pytest
from httpx import AsyncClient
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from llm.mock import MockProvider
from models import Message, Statement, Trader, Transaction
from scripts.seed import (
    CAT,
    DAYS,
    DEMO_PHONE,
    SEED_STATEMENT_ID,
    build_plan,
    seed_demo_data,
    trading_days,
)
from services.ledger import INCOME_TYPES, OUTFLOW_TYPES, create_monthly_statement
from services.safety import hash_phone

ALL_TYPES = {"sale", "purchase", "expense", "loan_in", "loan_out"}

# One "now" for each weekday, so every weekly pattern is covered, plus a run made just
# after midnight and one made before the stall opens.
NOWS = [datetime(2026, 12, 1 + n, 13, 30, tzinfo=UTC) for n in range(7)] + [
    datetime(2026, 12, 5, 0, 10, tzinfo=UTC),
    datetime(2026, 12, 6, 5, 40, tzinfo=UTC),
]


def _aware(value: datetime) -> datetime:
    """SQLite hands timestamps back without their offset. They are stored in UTC."""
    return value if value.tzinfo else value.replace(tzinfo=UTC)


def _net(rows: list[tuple[str, str, Decimal]]) -> dict[str, Decimal]:
    net = {"USD": Decimal("0"), "ZiG": Decimal("0")}
    for tx_type, currency, amount in rows:
        net[currency] += amount if tx_type in INCOME_TYPES else -amount
    return net


async def _counts(db: AsyncSession) -> dict[str, int]:
    return {
        model.__tablename__: (
            await db.execute(select(func.count()).select_from(model))
        ).scalar_one()
        for model in (Trader, Transaction, Message, Statement)
    }


async def _demo_trader(db: AsyncSession) -> Trader:
    phone_hash = hash_phone(DEMO_PHONE, get_settings().phone_hash_salt)
    res = await db.execute(select(Trader).where(Trader.phone_hash == phone_hash))
    return res.scalar_one()


@pytest.mark.parametrize("now", NOWS)
def test_plan_reads_like_a_month_at_a_market_stall(now: datetime) -> None:
    plan = build_plan(now)
    txs = plan.transactions
    today = now.date()

    days = {tx.occurred_at.date() for tx in txs}
    assert 26 <= len(days) <= 28
    assert len(days) == len(trading_days(today))
    assert min(days) == today - timedelta(days=DAYS - 1)
    assert max(days) == today

    assert {tx.entry.tx_type for tx in txs} == ALL_TYPES
    assert {tx.entry.currency for tx in txs} == {"USD", "ZiG"}
    assert sum(tx.entry.tx_type.startswith("loan") for tx in txs) <= 6

    # Market price points: 50 cent steps in USD, steps of 5 in ZiG.
    for tx in txs:
        amount = Decimal(tx.entry.amount)
        assert amount > 0
        step = Decimal("0.5") if tx.entry.currency == "USD" else Decimal("5")
        assert amount % step == 0, tx.entry

    # ZiG is everyday money, not something that shows up on one or two items.
    assert len({tx.entry.item for tx in txs if tx.entry.currency == "ZiG"}) >= 4
    sales = [tx for tx in txs if tx.entry.tx_type == "sale"]
    assert any(tx.entry.quantity for tx in sales)
    assert any(tx.entry.quantity is None for tx in sales)
    restocks = [tx for tx in txs if tx.entry.tx_type == "purchase"]
    assert all(tx.entry.counterparty == "Mbare Musika" for tx in restocks)

    # Nothing is dated in the future, and every earlier day keeps market hours in Harare.
    for tx in txs:
        assert tx.occurred_at <= now
        if tx.occurred_at.date() != today:
            assert time(5, 0) <= tx.occurred_at.astimezone(CAT).time() <= time(18, 0)

    # Days differ from one another, and Sundays are the quiet ones.
    per_day: dict = {}
    for tx in txs:
        per_day.setdefault(tx.occurred_at.date(), []).append(tx)
    assert len({len(day_txs) for day_txs in per_day.values()}) >= 4

    def takings(day_txs: list) -> Decimal:
        return sum(
            (
                Decimal(t.entry.amount)
                for t in day_txs
                if t.entry.tx_type == "sale" and t.entry.currency == "USD"
            ),
            Decimal("0"),
        )

    by_weekday: dict[int, list[Decimal]] = {}
    for day, day_txs in per_day.items():
        if day < today - timedelta(days=1):  # yesterday and today are written by hand
            by_weekday.setdefault(day.weekday(), []).append(takings(day_txs))
    average = {wd: sum(vals) / len(vals) for wd, vals in by_weekday.items()}
    midweek = [v for wd in (0, 1, 2, 3) for v in by_weekday[wd]]
    assert min(average[4], average[5]) > sum(midweek) / len(midweek)
    if 6 in average:
        assert average[6] < min(average[wd] for wd in average if wd != 6)

    net = _net([(tx.entry.tx_type, tx.entry.currency, Decimal(tx.entry.amount)) for tx in txs])
    assert Decimal("100") <= net["USD"] <= Decimal("400")
    assert Decimal("0") < net["ZiG"] <= Decimal("3000")


@pytest.mark.parametrize("now", NOWS)
def test_plan_is_the_same_every_time(now: datetime) -> None:
    assert build_plan(now) == build_plan(now)


@pytest.mark.parametrize("now", NOWS)
async def test_sample_chat_matches_the_ledger(now: datetime) -> None:
    plan = build_plan(now)
    messages = plan.messages
    assert 6 <= len(messages) <= 10
    assert [m.direction for m in messages] == ["inbound", "outbound"] * (len(messages) // 2)
    assert [m.created_at for m in messages] == sorted(m.created_at for m in messages)
    assert all(m.created_at <= now for m in messages)

    inbound = [m for m in messages if m.direction == "inbound"]
    assert {m.language for m in inbound} == {"en", "sn", "nd"}
    assert sum(m.was_voice_note for m in inbound) == 1
    assert not any(m.was_voice_note for m in messages if m.direction == "outbound")
    for m in messages:
        assert "—" not in m.text and "–" not in m.text
        assert "bhuku" not in m.text.lower()

    linked: dict[str, list] = {}
    for tx in plan.transactions:
        if tx.message_id:
            linked.setdefault(tx.message_id, []).append(tx)
    assert max(len(group) for group in linked.values()) >= 2  # one message, several entries

    provider = MockProvider()
    for index, message in enumerate(messages):
        if message.direction != "inbound":
            continue
        reply = messages[index + 1]
        assert reply.created_at - message.created_at == timedelta(seconds=2)
        if message.id not in linked:
            # The only message that records nothing is the "today" command.
            assert message.text == "nhasi"
            assert reply.text.startswith("Nhasi (zvinyorwa ")
            continue
        entries = linked[message.id]
        assert all(tx.occurred_at == message.created_at for tx in entries)
        # The extraction step reads the message as exactly the entries seeded for it.
        extracted = await provider.extract(message.text)
        assert extracted.clarifying_question is None
        assert extracted.language == message.language == reply.language
        assert [
            (t.type, t.item, t.amount, t.currency, t.quantity) for t in extracted.transactions
        ] == [
            (
                tx.entry.tx_type,
                tx.entry.item,
                Decimal(tx.entry.amount),
                tx.entry.currency,
                tx.entry.quantity,
            )
            for tx in entries
        ]
        # The label is localized per trader language, so check the shape, not the word.
        assert "✅" in reply.text and ": " in reply.text
        for tx in entries:
            assert tx.entry.item in reply.text


async def test_seed_creates_the_demo_trader_with_a_month_of_entries(
    db_session: AsyncSession,
) -> None:
    summary = await seed_demo_data(db_session)

    trader = await _demo_trader(db_session)
    assert trader.name == "Mai Chipo's Market Stall"
    assert trader.id == summary.trader_id
    assert trader.consent_opt_in and trader.consent_lender_share

    res = await db_session.execute(select(Transaction).where(Transaction.trader_id == trader.id))
    txs = list(res.scalars().all())
    assert len(txs) == summary.transactions
    assert {tx.tx_type for tx in txs} == ALL_TYPES
    assert {tx.currency for tx in txs} == {"USD", "ZiG"}
    days = {tx.occurred_at.date() for tx in txs}
    assert 26 <= len(days) <= 28
    assert (max(days) - min(days)).days == DAYS - 1
    # Each entry was logged when it happened, which is what "undo" goes by.
    assert all(tx.created_at == tx.occurred_at for tx in txs)
    assert all(0.7 <= tx.confidence <= 1.0 for tx in txs)


async def test_seed_statement_totals_match_the_ledger(db_session: AsyncSession) -> None:
    summary = await seed_demo_data(db_session)
    trader = await _demo_trader(db_session)

    res = await db_session.execute(select(Statement).where(Statement.trader_id == trader.id))
    statements = list(res.scalars().all())
    assert len(statements) == 1
    stmt = statements[0]
    assert stmt.id == summary.statement_id == SEED_STATEMENT_ID

    res = await db_session.execute(select(Transaction).where(Transaction.trader_id == trader.id))
    txs = list(res.scalars().all())

    def total(currency: str, types: set[str]) -> Decimal:
        return sum(
            (tx.amount for tx in txs if tx.currency == currency and tx.tx_type in types),
            Decimal("0"),
        )

    assert stmt.total_income_usd == total("USD", INCOME_TYPES)
    assert stmt.total_expenses_usd == total("USD", OUTFLOW_TYPES)
    assert stmt.net_usd == stmt.total_income_usd - stmt.total_expenses_usd == summary.net["USD"]
    assert stmt.total_income_zig == total("ZiG", INCOME_TYPES)
    assert stmt.total_expenses_zig == total("ZiG", OUTFLOW_TYPES)
    assert stmt.net_zig == stmt.total_income_zig - stmt.total_expenses_zig == summary.net["ZiG"]
    assert stmt.active_trading_days == len({tx.occurred_at.date() for tx in txs})
    assert stmt.net_usd > 0
    assert _aware(stmt.share_expires_at) > datetime.now(UTC)

    # The same figures the "statement" command would give the trader right now.
    fresh, _ = await create_monthly_statement(db_session, trader, days=DAYS)
    for field in (
        "total_income_usd",
        "total_expenses_usd",
        "net_usd",
        "total_income_zig",
        "total_expenses_zig",
        "net_zig",
        "active_trading_days",
    ):
        assert getattr(fresh, field) == getattr(stmt, field), field


async def test_seed_chat_history_links_to_transactions(db_session: AsyncSession) -> None:
    await seed_demo_data(db_session)
    trader = await _demo_trader(db_session)

    res = await db_session.execute(
        select(Message).where(Message.trader_id == trader.id).order_by(Message.created_at)
    )
    messages = list(res.scalars().all())
    assert 6 <= len(messages) <= 10
    assert sum(m.was_voice_note for m in messages) == 1
    by_id = {m.id: m for m in messages}

    res = await db_session.execute(
        select(Transaction).where(Transaction.source_message_id.is_not(None))
    )
    linked = list(res.scalars().all())
    assert len(linked) >= 5
    for tx in linked:
        source = by_id[tx.source_message_id]
        assert source.direction == "inbound"
        assert tx.occurred_at == source.created_at

    # The last recorded message is also the newest entry in the ledger, so an "undo"
    # sent straight after seeding takes back what the chat shows last.
    res = await db_session.execute(
        select(Transaction).order_by(Transaction.created_at.desc()).limit(1)
    )
    newest = res.scalar_one()
    assert newest.source_message_id is not None
    assert by_id[newest.source_message_id].raw_text == "sold tomatoes $14 and 2 crates of eggs $12"


async def test_seed_is_idempotent(db_session: AsyncSession) -> None:
    await seed_demo_data(db_session)
    first = await _counts(db_session)
    ids = set((await db_session.execute(select(Transaction.id))).scalars().all())
    token = (await db_session.execute(select(Statement.share_token))).scalar_one()
    assert first["traders"] == 1 and first["statements"] == 1

    for _ in range(2):
        await seed_demo_data(db_session)
        assert await _counts(db_session) == first
        assert set((await db_session.execute(select(Transaction.id))).scalars().all()) == ids
        # A lender link copied before the re-seed keeps working.
        assert (await db_session.execute(select(Statement.share_token))).scalar_one() == token


async def test_seed_repairs_a_half_finished_run(db_session: AsyncSession) -> None:
    await seed_demo_data(db_session)
    expected = await _counts(db_session)
    trader = await _demo_trader(db_session)

    # Lose half the ledger, the statement and a reply, rename the trader, and put back
    # the two sample messages the first version of the script used to write.
    res = await db_session.execute(select(Transaction).order_by(Transaction.occurred_at))
    for tx in list(res.scalars().all())[::2]:
        await db_session.delete(tx)
    await db_session.delete(await db_session.get(Statement, SEED_STATEMENT_ID))
    res = await db_session.execute(select(Message).where(Message.direction == "outbound").limit(1))
    await db_session.delete(res.scalar_one())
    trader.name = "Mai Chipo"
    for direction, text in (
        ("inbound", "ndatengesa madomasi $15 ne hanyanisi $6"),
        (
            "outbound",
            "Recorded: sale, tomatoes, $15.00; sale, onions, $6.00 ✅. "
            "Pindura 'undo' kana 'dzosa' kuti ugadzire.",
        ),
    ):
        db_session.add(
            Message(trader_id=trader.id, channel="webchat", direction=direction, raw_text=text)
        )
    await db_session.commit()

    await seed_demo_data(db_session)
    assert await _counts(db_session) == expected
    assert (await _demo_trader(db_session)).name == "Mai Chipo's Market Stall"


async def test_seed_fills_in_a_trader_who_has_no_entries_yet(db_session: AsyncSession) -> None:
    """Opening the demo chat before seeding creates the trader with an empty ledger."""
    phone_hash = hash_phone(DEMO_PHONE, get_settings().phone_hash_salt)
    db_session.add(Trader(phone_hash=phone_hash, name="Mai Chipo", language="en"))
    await db_session.commit()

    await seed_demo_data(db_session)
    first = await _counts(db_session)
    await seed_demo_data(db_session)
    assert await _counts(db_session) == first
    assert first["traders"] == 1 and first["statements"] == 1 and first["messages"] >= 6


async def test_seed_keeps_entries_added_in_the_demo_chat(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_demo_data(db_session)
    before = await _counts(db_session)

    resp = await client.post(
        "/channels/webchat", json={"phone": DEMO_PHONE, "text": "ndatengesa madomasi $12"}
    )
    assert resp.status_code == 200
    recorded = resp.json()["recorded_transaction_ids"]
    assert len(recorded) == 1

    await seed_demo_data(db_session)
    after = await _counts(db_session)
    assert after["transactions"] == before["transactions"] + 1
    assert after["messages"] == before["messages"] + 2
    assert after["statements"] == before["statements"]
    assert await db_session.get(Transaction, recorded[0]) is not None


async def test_undo_after_seeding_takes_back_the_last_chat_message(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    await seed_demo_data(db_session)
    before = await _counts(db_session)

    resp = await client.post("/channels/webchat", json={"phone": DEMO_PHONE, "text": "undo"})
    assert resp.status_code == 200
    assert resp.json()["reply"] == "Zvadzoswa: sale, tomatoes, $14.00; sale, eggs, $12.00 ↩️"
    assert (await _counts(db_session))["transactions"] == before["transactions"] - 2

    # Seeding again puts the two entries back.
    await seed_demo_data(db_session)
    assert (await _counts(db_session))["transactions"] == before["transactions"]
