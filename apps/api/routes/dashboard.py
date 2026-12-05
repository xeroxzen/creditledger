import logging
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import get_db
from llm import get_llm_provider
from llm.base import LLMProvider
from models import Message, Statement, Trader, Transaction
from schemas import (
    DailyChartPoint,
    DashboardSummary,
    MessageOut,
    MonthSummaryOut,
    StatementOut,
    TraderLookup,
    TraderOut,
    TransactionOut,
    TransactionUpdate,
)
from services.export import (
    MonthFigures,
    filename_slug,
    ledger_csv,
    monthly_figures,
    months_csv,
)
from services.ledger import (
    INCOME_TYPES,
    OUTFLOW_TYPES,
    create_monthly_statement,
    generate_weekly_insights,
)
from services.pdf_statement import generate_statement_pdf
from services.safety import hash_phone
from services.timeutil import is_future_month, month_bounds, parse_month

router = APIRouter(prefix="/api", tags=["dashboard"])

logger = logging.getLogger("creditledger.dashboard")

# The dashboard reloads the summary after every chat message and every edit. Insights only
# change when the ledger does, so they are kept per trader and regenerated only when the
# ledger's fingerprint changes. This keeps a live model from being called on every page load.
_insights_cache: dict[str, tuple[tuple[object, ...], list[str]]] = {}


def _ledger_fingerprint(trader: Trader, txs: list[Transaction]) -> tuple[object, ...]:
    return (
        trader.language,
        len(txs),
        str(sum((t.amount for t in txs), Decimal("0.00"))),
        max((t.occurred_at.isoformat() for t in txs), default=""),
        datetime.now(UTC).date().isoformat(),
    )


async def _insights_for(
    db: AsyncSession, llm: LLMProvider, trader: Trader, txs: list[Transaction]
) -> list[str]:
    fingerprint = _ledger_fingerprint(trader, txs)
    cached = _insights_cache.get(trader.id)
    if cached and cached[0] == fingerprint:
        return cached[1]
    try:
        insights = await generate_weekly_insights(db, llm, trader)
    except Exception:
        # Insights are a nice-to-have. A model outage, a spent quota or a malformed reply must
        # not take the figures, the chart and the ledger down with it.
        logger.warning("Weekly insights unavailable for trader %s", trader.id, exc_info=True)
        return cached[1] if cached else []
    _insights_cache[trader.id] = (fingerprint, insights)
    return insights


@router.get("/traders", response_model=list[TraderOut])
async def list_traders(db: AsyncSession = Depends(get_db)) -> list[Trader]:
    res = await db.execute(select(Trader).order_by(desc(Trader.created_at)))
    return list(res.scalars().all())


def _phone_from_query(phone: str) -> str:
    # In a query string a bare "+" decodes to a space, so "?phone=+263771000001" arrives as
    # " 263771000001". Put the plus back rather than answer 404 for an unencoded number.
    if phone.startswith(" ") and phone.strip().isdigit():
        return "+" + phone.strip()
    return phone


async def _trader_by_phone(db: AsyncSession, phone: str) -> Trader:
    phone_hash = hash_phone(phone, get_settings().phone_hash_salt)
    res = await db.execute(select(Trader).where(Trader.phone_hash == phone_hash))
    trader = res.scalar_one_or_none()
    if trader is None:
        raise HTTPException(status_code=404, detail="No trader is registered with that number")
    return trader


# Declared before every /traders/{trader_id}/... route so "lookup" is never read as an id.
@router.get("/traders/lookup", response_model=TraderOut)
async def lookup_trader(
    phone: str = Query(min_length=3, max_length=40),
    db: AsyncSession = Depends(get_db),
) -> Trader:
    """Find a trader by phone number, so the demo can open its own trader every time.

    The number is hashed with the same salted HMAC used when messages arrive and compared
    with the stored hash. It is never stored and this code never logs it.

    Demo only. A phone number in a query string is not good practice: web servers and
    proxies, uvicorn's access log included, write query strings to their logs. This endpoint
    exists for the local demo, and the whole dashboard API is unauthenticated and documented
    as demo-only in SAFETY.md. Send the number URL-encoded ("%2B263..."). Prefer the POST
    form below, which keeps the number out of the URL.
    """
    return await _trader_by_phone(db, _phone_from_query(phone))


@router.post("/traders/lookup", response_model=TraderOut)
async def lookup_trader_by_body(
    payload: TraderLookup,
    db: AsyncSession = Depends(get_db),
) -> Trader:
    """The same lookup with the number in the JSON body, so it stays out of URLs and logs.

    Demo only, like the rest of the dashboard API (see SAFETY.md).
    """
    return await _trader_by_phone(db, payload.phone)


async def _require_trader(db: AsyncSession, trader_id: str) -> Trader:
    trader = await db.get(Trader, trader_id)
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")
    return trader


def _month_or_422(month: str) -> tuple[int, int]:
    try:
        return parse_month(month)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


async def _ledger_rows(
    db: AsyncSession, trader_id: str, month: tuple[int, int] | None = None
) -> list[Transaction]:
    """A trader's entries, oldest first, for one local calendar month or for all time."""
    query = select(Transaction).where(Transaction.trader_id == trader_id)
    if month is not None:
        start, end = month_bounds(*month)
        query = query.where(Transaction.occurred_at >= start, Transaction.occurred_at <= end)
    res = await db.execute(query.order_by(Transaction.occurred_at, Transaction.created_at))
    return list(res.scalars().all())


def _csv_download(body: str, filename: str) -> Response:
    return Response(
        content=body.encode("utf-8"),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/traders/{trader_id}/months", response_model=list[MonthSummaryOut])
async def list_months(trader_id: str, db: AsyncSession = Depends(get_db)) -> list[MonthFigures]:
    """Per-month balance sheet: one row per local calendar month with entries, newest first."""
    trader = await _require_trader(db, trader_id)
    return monthly_figures(await _ledger_rows(db, trader.id))


@router.get("/traders/{trader_id}/months.csv")
async def download_months_csv(trader_id: str, db: AsyncSession = Depends(get_db)) -> Response:
    """The per-month balance sheet as a CSV download."""
    trader = await _require_trader(db, trader_id)
    body = months_csv(monthly_figures(await _ledger_rows(db, trader.id)))
    return _csv_download(body, f"creditledger-{filename_slug(trader.name)}-months.csv")


@router.get("/traders/{trader_id}/transactions.csv")
async def download_transactions_csv(
    trader_id: str,
    month: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> Response:
    """The ledger as a CSV download: every entry, or one local calendar month (YYYY-MM)."""
    trader = await _require_trader(db, trader_id)
    chosen = _month_or_422(month) if month is not None else None
    body = ledger_csv(await _ledger_rows(db, trader.id, chosen))
    scope = f"{chosen[0]:04d}-{chosen[1]:02d}" if chosen else "all"
    return _csv_download(body, f"creditledger-{filename_slug(trader.name)}-{scope}.csv")


@router.get("/traders/{trader_id}/summary", response_model=DashboardSummary)
async def get_trader_summary(
    trader_id: str,
    days: int = 30,
    db: AsyncSession = Depends(get_db),
    llm: LLMProvider = Depends(get_llm_provider),
) -> DashboardSummary:
    trader = await db.get(Trader, trader_id)
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")

    since = datetime.now(UTC) - timedelta(days=days)
    res = await db.execute(
        select(Transaction)
        .where(Transaction.trader_id == trader.id, Transaction.occurred_at >= since)
        .order_by(Transaction.occurred_at)
    )
    txs = list(res.scalars().all())

    inc_usd = sum(
        (t.amount for t in txs if t.currency == "USD" and t.tx_type in INCOME_TYPES),
        Decimal("0.00"),
    )
    exp_usd = sum(
        (t.amount for t in txs if t.currency == "USD" and t.tx_type in OUTFLOW_TYPES),
        Decimal("0.00"),
    )
    inc_zig = sum(
        (t.amount for t in txs if t.currency == "ZiG" and t.tx_type in INCOME_TYPES),
        Decimal("0.00"),
    )
    exp_zig = sum(
        (t.amount for t in txs if t.currency == "ZiG" and t.tx_type in OUTFLOW_TYPES),
        Decimal("0.00"),
    )

    daily_map: dict[str, dict[str, float]] = defaultdict(lambda: {"income": 0.0, "expenses": 0.0})
    for tx in txs:
        if tx.currency != "USD":
            continue
        day_key = tx.occurred_at.strftime("%Y-%m-%d")
        if tx.tx_type in INCOME_TYPES:
            daily_map[day_key]["income"] += float(tx.amount)
        elif tx.tx_type in OUTFLOW_TYPES:
            daily_map[day_key]["expenses"] += float(tx.amount)

    daily_series = [
        DailyChartPoint(
            date=d,
            income_usd=round(vals["income"], 2),
            expenses_usd=round(vals["expenses"], 2),
            net_usd=round(vals["income"] - vals["expenses"], 2),
        )
        for d, vals in sorted(daily_map.items())
    ]

    insights = await _insights_for(db, llm, trader, txs)

    return DashboardSummary(
        trader=TraderOut.model_validate(trader),
        total_income_usd=round(float(inc_usd), 2),
        total_expenses_usd=round(float(exp_usd), 2),
        net_usd=round(float(inc_usd - exp_usd), 2),
        total_income_zig=round(float(inc_zig), 2),
        total_expenses_zig=round(float(exp_zig), 2),
        net_zig=round(float(inc_zig - exp_zig), 2),
        transaction_count=len(txs),
        active_trading_days=len({t.occurred_at.date() for t in txs}),
        daily_series=daily_series,
        insights=insights,
    )


@router.get("/traders/{trader_id}/transactions", response_model=list[TransactionOut])
async def list_transactions(
    trader_id: str,
    limit: int = 100,
    db: AsyncSession = Depends(get_db),
) -> list[Transaction]:
    res = await db.execute(
        select(Transaction)
        .where(Transaction.trader_id == trader_id)
        .order_by(desc(Transaction.occurred_at), desc(Transaction.created_at))
        .limit(limit)
    )
    return list(res.scalars().all())


async def _editable_transaction(db: AsyncSession, tx_id: str) -> Transaction:
    """These routes are unauthenticated, so they only touch entries recorded from a chat
    message. Imported history (the demo trader's seed) has no source message and is
    read-only here."""
    tx = await db.get(Transaction, tx_id)
    if not tx:
        raise HTTPException(status_code=404, detail="Transaction not found")
    if tx.source_message_id is None:
        raise HTTPException(
            status_code=403,
            detail=(
                "This entry is part of the sample history and can't be changed. "
                "Entries added in the chat can."
            ),
        )
    return tx


@router.patch("/transactions/{tx_id}", response_model=TransactionOut)
async def update_transaction(
    tx_id: str,
    payload: TransactionUpdate,
    db: AsyncSession = Depends(get_db),
) -> Transaction:
    tx = await _editable_transaction(db, tx_id)
    updates = payload.model_dump(exclude_unset=True)
    for key, val in updates.items():
        setattr(tx, key, val)
    tx.is_edited = True
    await db.commit()
    await db.refresh(tx)
    return tx


@router.delete("/transactions/{tx_id}", status_code=204)
async def delete_transaction(tx_id: str, db: AsyncSession = Depends(get_db)) -> Response:
    tx = await _editable_transaction(db, tx_id)
    await db.delete(tx)
    await db.commit()
    return Response(status_code=204)


@router.get("/traders/{trader_id}/messages", response_model=list[MessageOut])
async def list_messages(
    trader_id: str,
    limit: int = 50,
    db: AsyncSession = Depends(get_db),
) -> list[Message]:
    res = await db.execute(
        select(Message)
        .where(Message.trader_id == trader_id)
        .order_by(desc(Message.created_at), desc(Message.id))
        .limit(limit)
    )
    # The newest `limit` messages, handed back oldest first so a chat can render them in order.
    return list(reversed(res.scalars().all()))


@router.post("/traders/{trader_id}/statements", response_model=StatementOut)
async def create_statement_endpoint(
    trader_id: str,
    days: int = 30,
    month: str | None = None,
    db: AsyncSession = Depends(get_db),
) -> Statement:
    """Create a statement for the last `days` days, or for one calendar month (`month=YYYY-MM`).

    A month is read in the trader's local time (Africa/Harare) and wins over `days`. A month
    with no entries is allowed and gives an empty statement; a month that has not started is
    refused.
    """
    trader = await _require_trader(db, trader_id)
    if month is None:
        stmt, _ = await create_monthly_statement(db, trader, days=days)
        return stmt
    year, month_number = _month_or_422(month)
    if is_future_month(year, month_number):
        raise HTTPException(
            status_code=422,
            detail=f"{month} has not started yet, so there is no statement for it",
        )
    stmt, _ = await create_monthly_statement(db, trader, period=month_bounds(year, month_number))
    return stmt


@router.get("/traders/{trader_id}/statements", response_model=list[StatementOut])
async def list_statements(trader_id: str, db: AsyncSession = Depends(get_db)) -> list[Statement]:
    res = await db.execute(
        select(Statement)
        .where(Statement.trader_id == trader_id)
        .order_by(desc(Statement.created_at))
    )
    return list(res.scalars().all())


async def _statement_pdf_response(
    db: AsyncSession, stmt: Statement, *, disposition: str, filename_prefix: str
) -> Response:
    trader = await db.get(Trader, stmt.trader_id)
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")

    tx_res = await db.execute(
        select(Transaction)
        .where(
            Transaction.trader_id == trader.id,
            Transaction.occurred_at >= stmt.period_start,
            Transaction.occurred_at <= stmt.period_end,
        )
        .order_by(desc(Transaction.occurred_at), desc(Transaction.created_at))
    )
    txs = list(tx_res.scalars().all())
    pdf_bytes = generate_statement_pdf(trader, stmt, txs)
    filename = f"{filename_prefix}-{stmt.id[:8]}.pdf"
    return Response(
        content=pdf_bytes,
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disposition}; filename="{filename}"'},
    )


@router.get("/statements/{statement_id}/pdf")
async def download_statement_pdf(
    statement_id: str,
    db: AsyncSession = Depends(get_db),
) -> Response:
    stmt = await db.get(Statement, statement_id)
    if not stmt:
        raise HTTPException(status_code=404, detail="Statement not found")
    return await _statement_pdf_response(
        db, stmt, disposition="attachment", filename_prefix="creditledger-statement"
    )


@router.get("/statements/share/{share_token}/pdf")
async def download_shared_statement_pdf(
    share_token: str,
    db: AsyncSession = Depends(get_db),
) -> Response:
    res = await db.execute(select(Statement).where(Statement.share_token == share_token))
    stmt = res.scalar_one_or_none()
    if not stmt:
        raise HTTPException(status_code=404, detail="Share link not found")

    now = datetime.now(UTC)
    expires = stmt.share_expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    if now > expires:
        raise HTTPException(status_code=410, detail="This statement share link has expired")

    return await _statement_pdf_response(
        db, stmt, disposition="inline", filename_prefix="creditledger-shared-statement"
    )
