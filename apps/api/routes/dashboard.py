import logging
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from llm import get_llm_provider
from llm.base import LLMProvider
from models import Message, Statement, Trader, Transaction
from schemas import (
    DailyChartPoint,
    DashboardSummary,
    MessageOut,
    StatementOut,
    TraderOut,
    TransactionOut,
    TransactionUpdate,
)
from services.ledger import (
    INCOME_TYPES,
    OUTFLOW_TYPES,
    create_monthly_statement,
    generate_weekly_insights,
)
from services.pdf_statement import generate_statement_pdf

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
        .order_by(Message.created_at)
        .limit(limit)
    )
    return list(res.scalars().all())


@router.post("/traders/{trader_id}/statements", response_model=StatementOut)
async def create_statement_endpoint(
    trader_id: str,
    days: int = 30,
    db: AsyncSession = Depends(get_db),
) -> Statement:
    trader = await db.get(Trader, trader_id)
    if not trader:
        raise HTTPException(status_code=404, detail="Trader not found")
    stmt, _ = await create_monthly_statement(db, trader, days=days)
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
