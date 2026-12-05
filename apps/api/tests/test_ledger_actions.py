"""Months, month statements, CSV downloads, latest messages, trader lookup, model and latency."""

import asyncio
import csv
import json
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import BytesIO, StringIO
from types import SimpleNamespace
from typing import Any
from unittest.mock import AsyncMock, MagicMock

import pytest
from httpx import AsyncClient
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import Settings, get_settings
from llm import get_llm_provider
from llm.base import extraction_model, reset_extraction_model
from llm.caimex import CaimexProvider
from main import app
from models import Message, Statement, Trader, Transaction
from services.export import filename_slug, safe_cell
from services.safety import hash_phone
from services.timeutil import (
    LOCAL_TZ,
    calendar_month_of_period,
    is_future_month,
    month_bounds,
    parse_month,
)

PHONE = "+263771000042"


def _local(year: int, month: int, day: int, hour: int = 12, minute: int = 0) -> datetime:
    """A Harare wall-clock time as the UTC instant the database stores."""
    return datetime(year, month, day, hour, minute, tzinfo=LOCAL_TZ).astimezone(UTC)


async def _trader(db: AsyncSession, name: str = "Mai Chipo's Market Stall") -> Trader:
    trader = Trader(
        phone_hash=hash_phone(PHONE, get_settings().phone_hash_salt),
        name=name,
        consent_opt_in=True,
    )
    db.add(trader)
    await db.commit()
    await db.refresh(trader)
    return trader


async def _add(
    db: AsyncSession,
    trader: Trader,
    when: datetime,
    tx_type: str,
    item: str,
    amount: str,
    currency: str = "USD",
    **extra: Any,
) -> Transaction:
    tx = Transaction(
        trader_id=trader.id,
        tx_type=tx_type,
        item=item,
        amount=Decimal(amount),
        currency=currency,
        occurred_at=when,
        created_at=when,
        **extra,
    )
    db.add(tx)
    await db.commit()
    return tx


async def _two_months(db: AsyncSession) -> Trader:
    """October and November 2026, with entries placed just inside each month's local edges."""
    trader = await _trader(db)
    # 00:30 on 1 Nov in Harare is 22:30 on 31 Oct in UTC: it belongs to November.
    await _add(db, trader, _local(2026, 11, 1, 0, 30), "sale", "tomatoes", "20.00")
    await _add(db, trader, _local(2026, 11, 1, 9, 0), "expense", "kombi fare", "2.50")
    await _add(db, trader, _local(2026, 11, 14, 10, 0), "sale", "cabbages", "800.00", "ZiG")
    await _add(db, trader, _local(2026, 11, 14, 11, 0), "purchase", "onions", "300.00", "ZiG")
    # 23:30 on 30 Nov in Harare is still November.
    await _add(db, trader, _local(2026, 11, 30, 23, 30), "loan_in", "stokvel", "50.00")
    # 23:30 on 31 Oct in Harare is October, although 30 minutes from November.
    await _add(db, trader, _local(2026, 10, 31, 23, 30), "sale", "maize", "7.00")
    await _add(db, trader, _local(2026, 10, 5, 8, 0), "expense", "council levy", "1.25")
    return trader


def _rows(body: bytes) -> list[list[str]]:
    return list(csv.reader(StringIO(body.decode("utf-8-sig"))))


# --- timeutil ---


def test_month_bounds_are_harare_midnights_in_utc() -> None:
    start, end = month_bounds(2026, 11)
    assert start == datetime(2026, 10, 31, 22, 0, tzinfo=UTC)
    assert end == datetime(2026, 11, 30, 21, 59, 59, 999999, tzinfo=UTC)
    assert month_bounds(2026, 12)[1] == datetime(2026, 12, 31, 21, 59, 59, 999999, tzinfo=UTC)
    assert month_bounds(2028, 2)[1].astimezone(LOCAL_TZ).day == 29


def test_parse_month_is_strict() -> None:
    assert parse_month("2026-11") == (2026, 11)
    for bad in ("2026-13", "2026-00", "2026-1", "26-11", "2026/11", "november", "", "2026-11-01"):
        with pytest.raises(ValueError, match="YYYY-MM"):
            parse_month(bad)


def test_calendar_month_is_recognised_from_its_period_only() -> None:
    start, end = month_bounds(2026, 11)
    assert calendar_month_of_period(start, end) == (2026, 11)
    # SQLite hands the same instants back without a timezone.
    assert calendar_month_of_period(start.replace(tzinfo=None), end.replace(tzinfo=None)) == (
        2026,
        11,
    )
    now = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
    assert calendar_month_of_period(now - timedelta(days=30), now) is None


def test_future_month_is_judged_on_the_local_calendar() -> None:
    # 22:30 UTC on 30 Nov is already 1 Dec in Harare.
    late = datetime(2026, 11, 30, 22, 30, tzinfo=UTC)
    assert not is_future_month(2026, 12, now=late)
    assert is_future_month(2027, 1, now=late)


# --- 1. months ---


async def test_months_lists_local_calendar_months_newest_first(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trader = await _two_months(db_session)
    resp = await client.get(f"/api/traders/{trader.id}/months")
    assert resp.status_code == 200
    assert resp.json() == [
        {
            "month": "2026-11",
            "label": "November 2026",
            "entry_count": 5,
            "active_trading_days": 3,
            "totals": {
                "USD": {"income": "70.00", "outflow": "2.50", "net": "67.50"},
                "ZiG": {"income": "800.00", "outflow": "300.00", "net": "500.00"},
            },
        },
        {
            "month": "2026-10",
            "label": "October 2026",
            "entry_count": 2,
            "active_trading_days": 2,
            "totals": {
                "USD": {"income": "7.00", "outflow": "1.25", "net": "5.75"},
                "ZiG": {"income": "0.00", "outflow": "0.00", "net": "0.00"},
            },
        },
    ]


async def test_months_is_empty_for_a_new_trader_and_404_for_an_unknown_one(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trader = await _trader(db_session)
    assert (await client.get(f"/api/traders/{trader.id}/months")).json() == []
    assert (await client.get("/api/traders/nobody/months")).status_code == 404
    assert (await client.get("/api/traders/nobody/months.csv")).status_code == 404
    assert (await client.get("/api/traders/nobody/transactions.csv")).status_code == 404


# --- 2. statement for a chosen month ---


async def test_statement_for_a_month_covers_exactly_that_local_month(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trader = await _two_months(db_session)
    # 00:30 on 1 Dec in Harare: one half hour past the end of November.
    await _add(db_session, trader, _local(2026, 12, 1, 0, 30), "sale", "december eggs", "999.00")

    resp = await client.post(f"/api/traders/{trader.id}/statements?month=2026-11")
    assert resp.status_code == 200
    data = resp.json()
    assert data["period_start"].startswith("2026-10-31T22:00:00")
    assert data["period_end"].startswith("2026-11-30T21:59:59.999999")
    assert Decimal(data["total_income_usd"]) == Decimal("70.00")
    assert Decimal(data["total_expenses_usd"]) == Decimal("2.50")
    assert Decimal(data["net_usd"]) == Decimal("67.50")
    assert Decimal(data["total_income_zig"]) == Decimal("800.00")
    assert Decimal(data["total_expenses_zig"]) == Decimal("300.00")
    assert data["active_trading_days"] == 3

    pdf = await client.get(f"/api/statements/{data['id']}/pdf")
    assert pdf.status_code == 200
    text = " ".join(
        " ".join((page.extract_text() or "").split())
        for page in PdfReader(BytesIO(pdf.content)).pages
    )
    assert "Period: 01 Nov 2026 to 30 Nov 2026" in text
    assert "3 / 30 active days (10%)" in text
    assert "5 entries" in text
    # The entry made at 00:30 on 1 Nov is dated by the local calendar, not as 31 Oct (UTC).
    assert "2026-11-01 sale tomatoes" in text
    assert "2026-10-31" not in text
    assert "maize" not in text
    assert "december eggs" not in text
    assert "$70.00" in text and "ZiG 800.00" in text


async def test_statement_for_a_month_without_entries_is_empty(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trader = await _two_months(db_session)
    resp = await client.post(f"/api/traders/{trader.id}/statements?month=2026-02")
    assert resp.status_code == 200
    data = resp.json()
    assert Decimal(data["total_income_usd"]) == 0
    assert Decimal(data["total_income_zig"]) == 0
    assert data["active_trading_days"] == 0

    pdf = await client.get(f"/api/statements/{data['id']}/pdf")
    text = " ".join((PdfReader(BytesIO(pdf.content)).pages[0].extract_text() or "").split())
    assert "Period: 01 Feb 2026 to 28 Feb 2026" in text
    assert "0 / 28 active days (0%)" in text
    assert "No transactions recorded in this period" in text


@pytest.mark.parametrize("month", ["2026-13", "2026-1", "november", "2026-11-01", ""])
async def test_statement_rejects_a_malformed_month(
    client: AsyncClient, db_session: AsyncSession, month: str
) -> None:
    trader = await _trader(db_session)
    resp = await client.post(f"/api/traders/{trader.id}/statements", params={"month": month})
    assert resp.status_code == 422
    assert resp.json()["detail"] == "month must be YYYY-MM, for example 2026-11"
    assert (await db_session.execute(select(Statement))).scalars().all() == []


async def test_statement_rejects_a_future_month_and_allows_the_current_one(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trader = await _trader(db_session)
    today = datetime.now(LOCAL_TZ)
    next_month = (today.year + 1, 1) if today.month == 12 else (today.year, today.month + 1)

    future = await client.post(
        f"/api/traders/{trader.id}/statements",
        params={"month": f"{next_month[0]:04d}-{next_month[1]:02d}"},
    )
    assert future.status_code == 422
    assert "has not started yet" in future.json()["detail"]

    current = await client.post(
        f"/api/traders/{trader.id}/statements", params={"month": today.strftime("%Y-%m")}
    )
    assert current.status_code == 200


async def test_statement_without_month_keeps_the_rolling_window(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trader = await _trader(db_session)
    now = datetime.now(UTC)
    await _add(db_session, trader, now - timedelta(days=3), "sale", "tomatoes", "10.00")
    await _add(db_session, trader, now - timedelta(days=20), "sale", "onions", "5.00")

    week = (await client.post(f"/api/traders/{trader.id}/statements?days=7")).json()
    assert Decimal(week["total_income_usd"]) == Decimal("10.00")
    default = (await client.post(f"/api/traders/{trader.id}/statements")).json()
    assert Decimal(default["total_income_usd"]) == Decimal("15.00")

    stmt = await db_session.get(Statement, default["id"])
    assert stmt is not None
    assert stmt.period_end - stmt.period_start == timedelta(days=30)
    assert calendar_month_of_period(stmt.period_start, stmt.period_end) is None


# --- 3. ledger export ---


async def test_transactions_csv_download(client: AsyncClient, db_session: AsyncSession) -> None:
    trader = await _trader(db_session)
    await _add(
        db_session,
        trader,
        _local(2026, 11, 1, 0, 30),
        "sale",
        "tomatoes, ripe",
        "1250.50",
        quantity=12,
        counterparty="Mai Tino",
        confidence=0.95,
    )
    await _add(
        db_session,
        trader,
        _local(2026, 11, 2, 14, 5),
        "expense",
        "kombi fare",
        "9500.75",
        "ZiG",
        confidence=0.8,
        is_edited=True,
    )

    resp = await client.get(f"/api/traders/{trader.id}/transactions.csv")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "text/csv; charset=utf-8"
    assert (
        resp.headers["content-disposition"]
        == 'attachment; filename="creditledger-mai-chipo-s-market-stall-all.csv"'
    )
    assert resp.content.startswith(b"\xef\xbb\xbf")
    assert _rows(resp.content) == [
        [
            "date",
            "time",
            "type",
            "item",
            "quantity",
            "counterparty",
            "currency",
            "money_in",
            "money_out",
            "confidence",
            "edited",
        ],
        [
            "2026-11-01",
            "00:30",
            "sale",
            "tomatoes, ripe",
            "12",
            "Mai Tino",
            "USD",
            "1250.50",
            "",
            "0.95",
            "no",
        ],
        [
            "2026-11-02",
            "14:05",
            "expense",
            "kombi fare",
            "",
            "",
            "ZiG",
            "",
            "9500.75",
            "0.80",
            "yes",
        ],
    ]


async def test_transactions_csv_for_one_month(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trader = await _two_months(db_session)

    october = await client.get(f"/api/traders/{trader.id}/transactions.csv?month=2026-10")
    assert october.headers["content-disposition"].endswith('-2026-10.csv"')
    assert [row[3] for row in _rows(october.content)[1:]] == ["council levy", "maize"]

    november = _rows(
        (await client.get(f"/api/traders/{trader.id}/transactions.csv?month=2026-11")).content
    )
    assert [row[0] for row in november[1:]] == [
        "2026-11-01",
        "2026-11-01",
        "2026-11-14",
        "2026-11-14",
        "2026-11-30",
    ]

    empty = await client.get(f"/api/traders/{trader.id}/transactions.csv?month=2026-02")
    assert empty.status_code == 200
    assert len(_rows(empty.content)) == 1

    bad = await client.get(f"/api/traders/{trader.id}/transactions.csv?month=2026-13")
    assert bad.status_code == 422
    assert bad.json()["detail"] == "month must be YYYY-MM, for example 2026-11"


@pytest.mark.parametrize(
    "dangerous",
    [
        '=HYPERLINK("http://evil.example","click")',
        "+263771000001",
        "-2+3",
        "@SUM(A1:A9)",
        "\t=1+1",
        "\r=1+1",
    ],
)
async def test_csv_cells_cannot_become_formulas(
    client: AsyncClient, db_session: AsyncSession, dangerous: str
) -> None:
    trader = await _trader(db_session)
    await _add(
        db_session,
        trader,
        _local(2026, 11, 3),
        "sale",
        dangerous,
        "5.00",
        counterparty=dangerous,
    )
    resp = await client.get(f"/api/traders/{trader.id}/transactions.csv")
    row = _rows(resp.content)[1]
    assert row[3] == "'" + dangerous
    assert row[5] == "'" + dangerous
    # Our own numeric cells are left as numbers.
    assert row[7] == "5.00"


def test_safe_cell_leaves_ordinary_text_alone() -> None:
    assert safe_cell("tomatoes") == "tomatoes"
    assert safe_cell("2 x bread") == "2 x bread"
    assert safe_cell("a=b") == "a=b"
    assert safe_cell(None) == ""
    assert safe_cell("=1+1") == "'=1+1"


def test_filename_slug_is_plain_ascii() -> None:
    assert filename_slug("Mai Chipo's Market Stall") == "mai-chipo-s-market-stall"
    assert filename_slug('x"; rm -rf\r\n/') == "x-rm-rf"
    assert filename_slug("Gogo MaNdlovu é") == "gogo-mandlovu"
    assert filename_slug("  ") == "trader"
    assert filename_slug(None) == "trader"


# --- 4. monthly balance sheet as a file ---


async def test_months_csv_download(client: AsyncClient, db_session: AsyncSession) -> None:
    trader = await _two_months(db_session)
    resp = await client.get(f"/api/traders/{trader.id}/months.csv")
    assert resp.status_code == 200
    assert resp.headers["content-type"] == "text/csv; charset=utf-8"
    assert (
        resp.headers["content-disposition"]
        == 'attachment; filename="creditledger-mai-chipo-s-market-stall-months.csv"'
    )
    assert resp.content.startswith(b"\xef\xbb\xbf")
    assert _rows(resp.content) == [
        [
            "month",
            "entries",
            "active_days",
            "usd_in",
            "usd_out",
            "usd_net",
            "zig_in",
            "zig_out",
            "zig_net",
        ],
        ["2026-11", "5", "3", "70.00", "2.50", "67.50", "800.00", "300.00", "500.00"],
        ["2026-10", "2", "2", "7.00", "1.25", "5.75", "0.00", "0.00", "0.00"],
    ]


async def test_months_csv_shows_a_loss_as_a_negative_number(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trader = await _trader(db_session)
    await _add(db_session, trader, _local(2026, 11, 3), "purchase", "stock", "40.00")
    await _add(db_session, trader, _local(2026, 11, 4), "sale", "tomatoes", "15.50")
    row = _rows((await client.get(f"/api/traders/{trader.id}/months.csv")).content)[1]
    assert row[3:6] == ["15.50", "40.00", "-24.50"]


# --- 5. latest messages ---


async def test_messages_returns_the_latest_in_ascending_order(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    trader = await _trader(db_session)
    start = datetime(2026, 11, 1, 8, 0, tzinfo=UTC)
    for n in range(12):
        db_session.add(
            Message(
                trader_id=trader.id,
                channel="webchat",
                direction="inbound" if n % 2 == 0 else "outbound",
                raw_text=f"message {n}",
                created_at=start + timedelta(minutes=n),
            )
        )
    await db_session.commit()

    resp = await client.get(f"/api/traders/{trader.id}/messages?limit=5")
    assert [m["raw_text"] for m in resp.json()] == [f"message {n}" for n in range(7, 12)]

    everything = await client.get(f"/api/traders/{trader.id}/messages?limit=50")
    assert [m["raw_text"] for m in everything.json()] == [f"message {n}" for n in range(12)]


async def test_a_new_chat_message_shows_up_once_the_limit_is_passed(
    client: AsyncClient, demo_phone: str
) -> None:
    trader_id = ""
    for n in range(1, 5):
        resp = await client.post(
            "/channels/webchat", json={"phone": demo_phone, "text": f"sold tomatoes ${n}"}
        )
        trader_id = resp.json()["trader_id"]
    # Eight messages are stored (four in, four replies); ask for the last two.
    latest = (await client.get(f"/api/traders/{trader_id}/messages?limit=2")).json()
    assert [m["direction"] for m in latest] == ["inbound", "outbound"]
    assert latest[0]["raw_text"] == "sold tomatoes $4"
    assert "$4.00" in latest[1]["raw_text"]


# --- 6. trader lookup ---


async def test_lookup_finds_the_trader_by_phone(client: AsyncClient, demo_phone: str) -> None:
    sent = await client.post(
        "/channels/webchat", json={"phone": demo_phone, "text": "sold tomatoes $3"}
    )
    trader_id = sent.json()["trader_id"]
    # A trader created later must not take the demo's place.
    await client.post("/channels/webchat", json={"phone": "+263772222222", "text": "sold eggs $1"})
    assert len((await client.get("/api/traders")).json()) == 2

    found = await client.get("/api/traders/lookup", params={"phone": demo_phone})
    assert found.status_code == 200
    body = found.json()
    assert body["id"] == trader_id
    assert body["phone_hash"] == hash_phone(demo_phone, get_settings().phone_hash_salt)
    assert demo_phone not in found.text

    # Spaces inside the number and an unencoded "+" (which arrives as a space) still match.
    spaced = await client.get("/api/traders/lookup", params={"phone": "+263 771 000 099"})
    assert spaced.json()["id"] == trader_id
    unencoded = await client.get(f"/api/traders/lookup?phone={demo_phone}")
    assert unencoded.json()["id"] == trader_id

    posted = await client.post("/api/traders/lookup", json={"phone": demo_phone})
    assert posted.status_code == 200
    assert posted.json()["id"] == trader_id


async def test_lookup_of_an_unknown_number_is_404_and_stores_nothing(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    resp = await client.get("/api/traders/lookup", params={"phone": "+263770000000"})
    assert resp.status_code == 404
    assert "+263770000000" not in resp.text
    assert (
        await client.post("/api/traders/lookup", json={"phone": "+263770000000"})
    ).status_code == 404
    assert (await db_session.execute(select(Trader))).scalars().all() == []
    assert (await client.get("/api/traders/lookup")).status_code == 422


async def test_lookup_is_not_read_as_a_trader_id(
    client: AsyncClient, db_session: AsyncSession
) -> None:
    # A trader whose id is literally "lookup" must not change what /traders/lookup means.
    db_session.add(Trader(id="lookup", phone_hash="h" * 64, name="Decoy", consent_opt_in=True))
    await db_session.commit()
    resp = await client.get("/api/traders/lookup", params={"phone": "+263770000000"})
    assert resp.status_code == 404
    assert resp.json()["detail"] == "No trader is registered with that number"
    # The id routes still work for that trader.
    assert (await client.get("/api/traders/lookup/months")).json() == []


# --- 7. model and latency on chat replies ---


async def test_mock_replies_carry_latency_and_no_model(
    client: AsyncClient, demo_phone: str
) -> None:
    text = await client.post(
        "/channels/webchat", json={"phone": demo_phone, "text": "sold tomatoes $3"}
    )
    data = text.json()
    assert data["model"] is None
    assert isinstance(data["latency_ms"], int) and data["latency_ms"] >= 0

    voice = await client.post(
        "/channels/webchat/voice",
        data={"phone": demo_phone, "consent_accepted": "true"},
        files={"audio": ("voice.ogg", b"shona-fake-audio-bytes", "audio/ogg")},
    )
    data = voice.json()
    assert len(data["recorded_transaction_ids"]) == 1
    assert data["model"] is None
    assert isinstance(data["latency_ms"], int) and data["latency_ms"] >= 0


_SALE = {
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
    "language": "en",
}


def _completion(model: str | None) -> SimpleNamespace:
    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(_SALE)))]
    )
    if model is not None:
        response.model = model
    return response


def _caimex(create: AsyncMock) -> CaimexProvider:
    fake = MagicMock()
    fake.chat.completions.create = create
    fake.moderations.create = AsyncMock(return_value=SimpleNamespace(results=[]))
    fake.audio.transcriptions.create = AsyncMock(
        return_value=SimpleNamespace(text="sold tomatoes $12")
    )
    settings = Settings(
        caimex_api_key="test-key",
        caimex_extract_model="caimex/auto",
        caimex_audio_model="audio-requested",
        caimex_fallback_models="",
    )
    return CaimexProvider(settings, client=fake)


async def test_reply_names_the_model_the_api_reported(client: AsyncClient, demo_phone: str) -> None:
    # Requested "caimex/auto"; the gateway answers with the model it actually routed to.
    provider = _caimex(AsyncMock(return_value=_completion("gemini-3.6-flash")))
    app.dependency_overrides[get_llm_provider] = lambda: provider

    recorded = await client.post(
        "/channels/webchat", json={"phone": demo_phone, "text": "sold tomatoes $12"}
    )
    data = recorded.json()
    assert len(data["recorded_transaction_ids"]) == 1
    assert data["model"] == "gemini-3.6-flash"
    assert isinstance(data["latency_ms"], int)

    # A command runs no extraction, so the earlier model must not carry over.
    today = await client.post("/channels/webchat", json={"phone": demo_phone, "text": "today"})
    assert today.json()["model"] is None
    assert isinstance(today.json()["latency_ms"], int)


async def test_reply_model_is_none_when_the_api_does_not_report_one(
    client: AsyncClient, demo_phone: str
) -> None:
    provider = _caimex(AsyncMock(return_value=_completion(None)))
    app.dependency_overrides[get_llm_provider] = lambda: provider
    resp = await client.post(
        "/channels/webchat", json={"phone": demo_phone, "text": "sold tomatoes $12"}
    )
    assert len(resp.json()["recorded_transaction_ids"]) == 1
    # Never the requested id ("caimex/auto") standing in for the one that answered.
    assert resp.json()["model"] is None


async def test_voice_reply_names_the_audio_model_or_the_fallback_extraction_model(
    client: AsyncClient, demo_phone: str
) -> None:
    provider = _caimex(AsyncMock(return_value=_completion("qwen3-omni-30b-a3b-instruct")))
    app.dependency_overrides[get_llm_provider] = lambda: provider
    form = {"phone": demo_phone, "consent_accepted": "true"}
    files = {"audio": ("voice.webm", b"fake-audio", "audio/webm")}

    direct = await client.post("/channels/webchat/voice", data=form, files=files)
    assert direct.json()["model"] == "qwen3-omni-30b-a3b-instruct"

    # Audio-direct fails, so speech-to-text plus the text extraction model does the work.
    provider.client.chat.completions.create = AsyncMock(
        side_effect=[RuntimeError("audio not supported"), _completion("gemini-3.5-flash-lite")]
    )
    fallback = await client.post("/channels/webchat/voice", data=form, files=files)
    assert len(fallback.json()["recorded_transaction_ids"]) == 1
    assert fallback.json()["model"] == "gemini-3.5-flash-lite"


async def test_model_does_not_leak_between_concurrent_requests() -> None:
    """One shared provider, two requests at once, each answered by a different model."""

    async def create(**kwargs: Any) -> SimpleNamespace:
        user_text = kwargs["messages"][-1]["content"]
        slow = "first" in user_text
        # The first request finishes last, after the second has noted its own model.
        await asyncio.sleep(0.05 if slow else 0.01)
        return _completion("model-a" if slow else "model-b")

    provider = _caimex(AsyncMock(side_effect=create))

    async def one_request(text: str) -> str | None:
        reset_extraction_model()
        await provider.extract(text)
        await asyncio.sleep(0.06)
        return extraction_model()

    first, second = await asyncio.gather(
        asyncio.create_task(one_request("first: sold tomatoes $12")),
        asyncio.create_task(one_request("second: sold onions $5")),
    )
    assert (first, second) == ("model-a", "model-b")


async def test_insight_completions_do_not_count_as_the_extraction_model() -> None:
    provider = _caimex(AsyncMock(return_value=_completion("gemini-3.6-flash")))
    reset_extraction_model()
    await provider.complete(
        messages=[{"role": "user", "content": "<ledger_summary>{}</ledger_summary>"}]
    )
    assert extraction_model() is None
