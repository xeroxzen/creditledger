"""Seed the demo trader, Mai Chipo's Market Stall, with 30 days of ledger entries.

Run it with `make seed` or `uv run python -m scripts.seed`. It is safe to run as often
as you like: every seeded row has a fixed id, each run replaces the seeded rows in one
database transaction, and entries the demo trader added through the chat are left alone.

The data is the same on every run (seeded random numbers), apart from the dates, which
always cover the 30 days ending today.
"""

import asyncio
import random
import uuid
from collections import Counter
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta, timezone
from decimal import Decimal

from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import AsyncSessionLocal
from llm.mock import detect_language
from models import Message, Statement, Trader, Transaction
from services.commands import message_language, today_message
from services.ledger import (
    INCOME_TYPES,
    OUTFLOW_TYPES,
    _format_confirmation,
    _totals_by_currency,
    create_monthly_statement,
)
from services.safety import hash_phone

DEMO_PHONE = "+263771000001"
TRADER_NAME = "Mai Chipo's Market Stall"
TRADER_LANGUAGE = "sn"
CHANNEL = "webchat"
DAYS = 30

# Harare time. Entries are written at market hours on the trader's clock and stored in UTC.
CAT = timezone(timedelta(hours=2))

_NAMESPACE = uuid.UUID("6f0c1c7e-2b0a-4f43-9d55-0c3e5d1e7a10")
SEED_STATEMENT_ID = str(uuid.uuid5(_NAMESPACE, "statement"))

# Confidence the extraction step gives each kind of entry when the message is clear.
CONFIDENCE = {"sale": 0.95, "purchase": 0.93, "expense": 0.92, "loan_in": 0.9, "loan_out": 0.9}

# The sample exchange written by the first version of this script. It did not match any
# ledger entry, so a database seeded back then has it removed.
_LEGACY_INBOUND = "ndatengesa madomasi $15 ne hanyanisi $6"
_LEGACY_OUTBOUND = (
    "Recorded: sale, tomatoes, $15.00; sale, onions, $6.00 ✅. "
    "Pindura 'undo' kana 'dzosa' kuti ugadzire."
)


@dataclass(frozen=True)
class Entry:
    tx_type: str
    item: str
    amount: str
    currency: str = "USD"
    quantity: float | None = None
    counterparty: str | None = None


@dataclass(frozen=True)
class Turn:
    """Something the trader logged at one moment: one or more entries, or a command.

    A turn with `text` is also seeded as chat history, with the reply the real pipeline
    gives. A turn without it only adds its entries to the ledger.
    """

    at: tuple[int, int]  # hour and minute, Harare time
    entries: tuple[Entry, ...] = ()
    text: str | None = None
    voice: bool = False
    command: str | None = None


@dataclass(frozen=True)
class SeedTx:
    id: str
    entry: Entry
    occurred_at: datetime
    message_id: str | None = None


@dataclass(frozen=True)
class SeedMessage:
    id: str
    direction: str
    text: str
    created_at: datetime
    language: str
    was_voice_note: bool = False


@dataclass(frozen=True)
class SeedPlan:
    transactions: list[SeedTx]
    messages: list[SeedMessage]


@dataclass(frozen=True)
class SeedSummary:
    trader_id: str
    trader_name: str
    statement_id: str
    transactions: int
    messages: int
    active_days: int
    by_type: dict[tuple[str, str], int]
    net: dict[str, Decimal]


# Yesterday and today are written out by hand so the sample chat can quote them exactly.
# Every message below is one the extraction step reads as the entries listed with it.
YESTERDAY: tuple[Turn, ...] = (
    Turn(
        at=(5, 50),
        text="ndatenga madomasi 2 crates $20 kuMbare Musika",
        voice=True,
        entries=(Entry("purchase", "tomatoes", "20", quantity=2, counterparty="Mbare Musika"),),
    ),
    Turn(at=(6, 25), entries=(Entry("expense", "transport", "2"),)),
    Turn(at=(9, 10), entries=(Entry("sale", "bananas", "6.50"),)),
    Turn(
        at=(12, 40),
        text="ngithengise amaqanda 2 crates $12",
        entries=(Entry("sale", "eggs", "12", quantity=2),),
    ),
    Turn(at=(14, 15), entries=(Entry("expense", "plastic bags", "50", "ZiG"),)),
    Turn(
        at=(16, 30),
        text="ndatengesa madomasi $15, hanyanisi $6, muriwo zig 90",
        entries=(
            Entry("sale", "tomatoes", "15"),
            Entry("sale", "onions", "6"),
            Entry("sale", "vegetables", "90", "ZiG"),
        ),
    ),
)

TODAY: tuple[Turn, ...] = (
    Turn(at=(6, 15), entries=(Entry("expense", "transport", "1"),)),
    Turn(at=(8, 20), entries=(Entry("sale", "vegetables", "120", "ZiG", quantity=8),)),
    Turn(
        at=(10, 45),
        text="sold tomatoes $14 and 2 crates of eggs $12",
        entries=(Entry("sale", "tomatoes", "14"), Entry("sale", "eggs", "12", quantity=2)),
    ),
    Turn(at=(10, 50), text="nhasi", command="today"),
)

# Loans are rare for a stall this size: one small stock loan from the savings club, paid
# back with the club's interest, and tomatoes given on credit to two regular customers,
# one of whom has paid. Keyed by days ago; each moves to an earlier day if that one is off.
LOANS: dict[int, tuple[tuple[int, int], Entry]] = {
    23: ((7, 30), Entry("loan_in", "stock loan", "20", counterparty="Mukando")),
    16: ((15, 20), Entry("loan_out", "tomatoes", "5", counterparty="Mai Tino")),
    12: ((11, 5), Entry("loan_in", "credit repayment", "5", counterparty="Mai Tino")),
    9: ((16, 40), Entry("loan_out", "loan repayment", "22", counterparty="Mukando")),
    4: ((13, 10), Entry("loan_out", "tomatoes", "3", counterparty="Mai Rudo")),
}

REST_DAY = 17  # one weekday off in the month, as happens with a funeral or a sick child


def _seed_id(kind: str, key: str) -> str:
    return str(uuid.uuid5(_NAMESPACE, f"{kind}:{key}"))


def _usd(value: float) -> str:
    """Round to the nearest 50 cents: nobody at a market stall prices in odd cents."""
    return f"{max(round(value * 2) / 2, 0.5):.2f}"


def _zig(value: float) -> str:
    """Round to the nearest ZiG 5."""
    return f"{max(round(value / 5) * 5, 5):.2f}"


def trading_days(today: date) -> list[int]:
    """Days ago (29 is the oldest, 0 is today) on which the stall was open.

    Every other Sunday is a day off, and so is one weekday. Today and yesterday are
    always open because the sample chat talks about them.
    """
    sundays = [d for d in range(DAYS) if (today - timedelta(days=d)).weekday() == 6]
    off = {d for k, d in enumerate(sundays) if k % 2 == 1}
    rest = REST_DAY
    while rest in off or (today - timedelta(days=rest)).weekday() == 6:
        rest += 1
    off.add(rest)
    return [d for d in range(DAYS - 1, -1, -1) if d not in off]


def _ordinary_day(days_ago: int, day: date) -> list[Turn]:
    """One generated trading day. The shape of the day depends on the weekday."""
    rng = random.Random(f"creditledger-demo-day-{days_ago}")
    weekday = day.weekday()
    sunday = weekday == 6
    # Fridays and Saturdays are the big days, Sundays are slow, and trade picks up
    # around month end when customers have been paid.
    busy = {0: 0.9, 4: 1.25, 5: 1.35, 6: 0.6}.get(weekday, 1.0)
    if day.day >= 28 or day.day <= 2:
        busy *= 1.15
    # On the big days more of the stall sells, not just more of each thing.
    lift = 0.25 if weekday in (4, 5) else 0.0

    turns: list[Turn] = []

    # Mbare Musika at dawn on Monday, Wednesday and Friday, then a kombi back with the load.
    restock = weekday in (0, 2, 4)
    if restock:
        crates = 3 if weekday == 4 else 2
        stock = [
            Entry(
                "purchase",
                "tomatoes",
                f"{crates * rng.choice([9, 10, 10, 11]):.2f}",
                quantity=crates,
                counterparty="Mbare Musika",
            )
        ]
        if weekday == 0:
            stock.append(
                Entry("purchase", "eggs", "22.50", quantity=5, counterparty="Mbare Musika")
            )
        else:
            stock.append(
                Entry(
                    "purchase",
                    "vegetables",
                    _usd(rng.uniform(6.5, 8.5)),
                    quantity=30,
                    counterparty="Mbare Musika",
                )
            )
            stock.append(
                Entry(
                    "purchase",
                    "bananas",
                    f"{rng.choice([8, 9, 9, 10]):.2f}",
                    quantity=1,
                    counterparty="Mbare Musika",
                )
            )
        if weekday in (0, 4):
            stock.append(
                Entry(
                    "purchase",
                    "onions",
                    f"{rng.choice([8, 9, 9]):.2f}",
                    quantity=1,
                    counterparty="Mbare Musika",
                )
            )
        turns.append(Turn(at=(5, rng.randint(10, 55)), entries=tuple(stock)))
        turns.append(
            Turn(at=(6, rng.randint(20, 50)), entries=(Entry("expense", "transport", "2"),))
        )
    elif rng.random() < 0.55:
        fare = Entry("expense", "transport", "30", "ZiG") if rng.random() < 0.4 else None
        fare = fare or Entry("expense", "transport", "1")
        turns.append(Turn(at=(6, rng.randint(30, 55)), entries=(fare,)))

    if weekday == 0:
        turns.append(
            Turn(
                at=(9, rng.randint(0, 40)),
                entries=(Entry("expense", "table fee", "5", counterparty="City Council"),),
            )
        )
    if weekday == 2:
        bags = Entry("expense", "plastic bags", f"{rng.choice([50, 60, 75]):.2f}", "ZiG")
        turns.append(Turn(at=(10, rng.randint(0, 50)), entries=(bags,)))
    if weekday == 5:
        airtime = Entry("expense", "airtime", f"{rng.choice([30, 50]):.2f}", "ZiG", None, "Econet")
        turns.append(Turn(at=(12, rng.randint(0, 50)), entries=(airtime,)))

    # Sales. Tomatoes sell every day; the rest come and go.
    sales = [Entry("sale", "tomatoes", _usd(rng.uniform(12.0, 19.0) * busy))]
    if rng.random() < 0.7 + lift:
        sales.append(Entry("sale", "onions", _usd(rng.uniform(4.0, 8.0) * busy)))
    if rng.random() < 0.7 + lift:
        bundles = max(round(rng.randint(6, 12) * busy), 3)
        if rng.random() < 0.5:
            # A bundle of covo or rape goes for ZiG 15 when the customer has no dollars.
            sales.append(Entry("sale", "vegetables", f"{bundles * 15:.2f}", "ZiG", bundles))
        else:
            sales.append(Entry("sale", "vegetables", f"{bundles * 0.5:.2f}", "USD", bundles))
    if rng.random() < 0.6 + lift:
        sales.append(Entry("sale", "bananas", _usd(rng.uniform(5.0, 9.0) * busy)))
    if rng.random() < 0.55 + lift:
        crates = 2 if rng.random() < 0.35 * busy else 1
        sales.append(Entry("sale", "eggs", f"{crates * 6:.2f}", quantity=crates))
    if rng.random() < 0.3:
        item = rng.choice(["tomatoes", "bananas", "onions"])
        sales.append(Entry("sale", item, _zig(rng.uniform(40.0, 110.0) * busy), "ZiG"))
    if sunday:
        sales = sales[:3]

    # Minutes after midnight, Harare time. Sundays start late and end early.
    first, last = (9 * 60, 14 * 60) if sunday else (8 * 60, 17 * 60 + 15)
    for minute, sale in zip(sorted(rng.sample(range(first, last), len(sales))), sales, strict=True):
        turns.append(Turn(at=divmod(minute, 60), entries=(sale,)))

    return turns


def _reply(turn: Turn, txs: list[Transaction], lang: str, day_txs: list[Transaction]) -> str:
    """The reply the pipeline sends for this turn, built by the pipeline's own functions."""
    if turn.command == "today":
        return today_message(lang, len(day_txs), _totals_by_currency(day_txs))
    return _format_confirmation(txs, lang)


def build_plan(now: datetime) -> SeedPlan:
    """Every seeded ledger entry and chat message for the 30 days ending at `now`."""
    today = now.astimezone(UTC).date()
    days = trading_days(today)

    schedule: dict[int, list[Turn]] = {}
    for days_ago in days:
        day = today - timedelta(days=days_ago)
        if days_ago == 0:
            schedule[days_ago] = list(TODAY)
        elif days_ago == 1:
            schedule[days_ago] = list(YESTERDAY)
        else:
            schedule[days_ago] = _ordinary_day(days_ago, day)
    for target, (at, entry) in LOANS.items():
        days_ago = target
        while days_ago not in schedule:
            days_ago += 1
        schedule[days_ago].append(Turn(at=at, entries=(entry,)))

    transactions: list[SeedTx] = []
    messages: list[SeedMessage] = []
    language = TRADER_LANGUAGE

    for days_ago in days:
        day = today - timedelta(days=days_ago)
        turns = sorted(schedule[days_ago], key=lambda t: t.at)
        day_txs: list[Transaction] = []
        tx_number = 0
        for index, turn in enumerate(turns):
            stamp = datetime.combine(day, time(*turn.at), tzinfo=CAT).astimezone(UTC)
            if days_ago == 0:
                # Nothing may be dated in the future. When the seed runs before today's
                # last entry, the later ones bunch up just before now, in the same order.
                stamp = min(stamp, now - timedelta(minutes=len(turns) - index))
                midnight = datetime.combine(day, time(0, 0), tzinfo=UTC)
                stamp = max(stamp, midnight + timedelta(seconds=5 * index))

            message_id = _seed_id("message", f"{days_ago}:{index}:in") if turn.text else None
            turn_txs: list[Transaction] = []
            for entry in turn.entries:
                transactions.append(
                    SeedTx(
                        id=_seed_id("transaction", f"{days_ago}:{tx_number}"),
                        entry=entry,
                        occurred_at=stamp,
                        message_id=message_id,
                    )
                )
                tx_number += 1
                turn_txs.append(
                    Transaction(
                        tx_type=entry.tx_type,
                        item=entry.item,
                        amount=Decimal(entry.amount),
                        currency=entry.currency,
                    )
                )
            day_txs.extend(turn_txs)

            if turn.text is None or message_id is None:
                continue
            # Same rules as the pipeline: a confirmation answers in the language of the
            # message, a command in the language the trader last used.
            detected = detect_language(turn.text)
            language = message_language(turn.text, detected) or language
            reply_language = language if turn.command else detected
            messages.append(
                SeedMessage(message_id, "inbound", turn.text, stamp, detected, turn.voice)
            )
            messages.append(
                SeedMessage(
                    id=_seed_id("message", f"{days_ago}:{index}:out"),
                    direction="outbound",
                    text=_reply(turn, turn_txs, reply_language, day_txs),
                    created_at=stamp + timedelta(seconds=2),
                    language=reply_language,
                )
            )

    return SeedPlan(transactions=transactions, messages=messages)


async def seed_demo_data(db: AsyncSession, now: datetime | None = None) -> SeedSummary:
    """Bring the demo trader to the seeded state. Running it again changes nothing."""
    now = now or datetime.now(UTC)
    settings = get_settings()
    phone_hash = hash_phone(DEMO_PHONE, settings.phone_hash_salt)
    plan = build_plan(now)

    res = await db.execute(select(Trader).where(Trader.phone_hash == phone_hash))
    trader = res.scalar_one_or_none()
    if trader is None:
        trader = Trader(phone_hash=phone_hash)
        db.add(trader)
    trader.name = TRADER_NAME
    trader.language = TRADER_LANGUAGE
    trader.business_type = "market_vendor"
    trader.consent_opt_in = True
    trader.consent_opt_in_at = now - timedelta(days=DAYS + 1)
    trader.consent_lender_share = True
    await db.flush()

    # Seeded rows are the ones with no source message (the chat pipeline always sets
    # one) and the ones hanging off a seeded message. Anything the trader added in the
    # demo chat is neither, so it survives a re-seed.
    seeded_message_ids = [m.id for m in plan.messages]
    await db.execute(
        delete(Transaction).where(
            Transaction.trader_id == trader.id,
            or_(
                Transaction.source_message_id.is_(None),
                Transaction.source_message_id.in_(seeded_message_ids),
            ),
        )
    )
    legacy = await db.execute(
        select(Message.id).where(
            Message.trader_id == trader.id,
            or_(
                Message.raw_text == _LEGACY_OUTBOUND,
                (Message.raw_text == _LEGACY_INBOUND) & ~Message.transactions.any(),
            ),
        )
    )
    await db.execute(
        delete(Message).where(Message.id.in_([*seeded_message_ids, *legacy.scalars().all()]))
    )

    db.add_all(
        Message(
            id=m.id,
            trader_id=trader.id,
            channel=CHANNEL,
            direction=m.direction,
            raw_text=m.text,
            was_voice_note=m.was_voice_note,
            language_detected=m.language,
            created_at=m.created_at,
        )
        for m in plan.messages
    )
    await db.flush()
    db.add_all(
        Transaction(
            id=tx.id,
            trader_id=trader.id,
            source_message_id=tx.message_id,
            tx_type=tx.entry.tx_type,
            item=tx.entry.item,
            quantity=tx.entry.quantity,
            amount=Decimal(tx.entry.amount),
            currency=tx.entry.currency,
            counterparty=tx.entry.counterparty,
            confidence=CONFIDENCE[tx.entry.tx_type],
            occurred_at=tx.occurred_at,
            # Logged the moment it happened. "undo" removes the newest entry by this.
            created_at=tx.occurred_at,
        )
        for tx in plan.transactions
    )

    # The statement is rebuilt on every run so its totals and period follow the ledger.
    # It keeps its id and its share link, so a link copied before a re-seed still opens.
    previous = await db.get(Statement, SEED_STATEMENT_ID)
    share_token = previous.share_token if previous else None
    if previous is not None:
        await db.delete(previous)
    await db.commit()

    statement, _ = await create_monthly_statement(db, trader, days=DAYS)
    statement.id = SEED_STATEMENT_ID
    if share_token:
        statement.share_token = share_token
    await db.commit()

    net: dict[str, Decimal] = {"USD": Decimal("0.00"), "ZiG": Decimal("0.00")}
    for tx in plan.transactions:
        amount = Decimal(tx.entry.amount)
        if tx.entry.tx_type in INCOME_TYPES:
            net[tx.entry.currency] += amount
        elif tx.entry.tx_type in OUTFLOW_TYPES:
            net[tx.entry.currency] -= amount

    return SeedSummary(
        trader_id=trader.id,
        trader_name=trader.name,
        statement_id=statement.id,
        transactions=len(plan.transactions),
        messages=len(plan.messages),
        active_days=len({tx.occurred_at.date() for tx in plan.transactions}),
        by_type=dict(Counter((tx.entry.tx_type, tx.entry.currency) for tx in plan.transactions)),
        net=net,
    )


async def main() -> None:
    async with AsyncSessionLocal() as db:
        summary = await seed_demo_data(db)
    print(
        f"Seeded '{summary.trader_name}' (id={summary.trader_id}): "
        f"{summary.transactions} ledger entries on {summary.active_days} trading days, "
        f"{summary.messages} chat messages, statement {summary.statement_id}."
    )
    print(f"Net over {DAYS} days: ${summary.net['USD']:,.2f} and ZiG {summary.net['ZiG']:,.2f}.")


if __name__ == "__main__":
    asyncio.run(main())
