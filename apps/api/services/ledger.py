from __future__ import annotations

import json
import logging
import secrets
from collections import Counter
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import delete, desc, select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from llm.base import (
    LLMProvider,
    LLMProviderError,
)
from llm.mock import detect_language
from models import Message, Statement, Trader, Transaction
from prompts import load_prompt
from schemas import ExtractionResult, WeeklyInsightsResult
from services.commands import (
    cashflow_lines,
    consent_prompt,
    deleted_message,
    format_money,
    help_message,
    message_language,
    nothing_to_undo_message,
    opted_in_message,
    parse_command,
    statement_message,
    today_message,
    undo_message,
    weekly_header,
)
from services.links import share_url
from services.safety import (
    detect_prompt_injection,
    detect_sensitive_data,
    hash_phone,
    moderation_warning,
    prompt_injection_warning,
    sensitive_data_warning,
)
from services.timeutil import to_local

logger = logging.getLogger("creditledger.ledger")

INCOME_TYPES = {"sale", "loan_in"}
OUTFLOW_TYPES = {"purchase", "expense", "loan_out"}

# How long a clarifying question stays open. An answer that arrives later than this is read
# as a new message of its own.
CLARIFICATION_WINDOW = timedelta(minutes=15)


@dataclass
class IncomingMessage:
    phone: str
    channel: str  # "whatsapp" | "webchat"
    text: str = ""
    audio_bytes: bytes | None = None
    audio_content_type: str = "audio/ogg"
    trader_name: str | None = None
    consent_confirmed: bool = False


@dataclass
class OutgoingReply:
    reply_text: str
    trader_id: str | None = None
    recorded_transaction_ids: list[str] = field(default_factory=list)
    statement_id: str | None = None
    share_token: str | None = None
    blocked_for_safety: bool = False
    needs_clarification: bool = False


def _describe(tx: Transaction) -> str:
    return f"{tx.tx_type}, {tx.item}, {format_money(tx.amount, tx.currency)}"


def _totals_by_currency(txs: list[Transaction]) -> dict[str, tuple[Decimal, Decimal]]:
    """Income and outflow per currency. USD and ZiG are kept apart on purpose."""
    totals: dict[str, tuple[Decimal, Decimal]] = {}
    for tx in txs:
        income, outflow = totals.get(tx.currency, (Decimal("0.00"), Decimal("0.00")))
        if tx.tx_type in INCOME_TYPES:
            income += tx.amount
        elif tx.tx_type in OUTFLOW_TYPES:
            outflow += tx.amount
        totals[tx.currency] = (income, outflow)
    return totals


async def _delete_all_trader_data(db: AsyncSession, trader: Trader) -> None:
    await db.execute(delete(Statement).where(Statement.trader_id == trader.id))
    await db.execute(delete(Transaction).where(Transaction.trader_id == trader.id))
    await db.execute(delete(Message).where(Message.trader_id == trader.id))
    await db.execute(delete(Trader).where(Trader.id == trader.id))
    await db.commit()


def _format_confirmation(txs: list[Transaction], lang: str) -> str:
    joined = "; ".join(_describe(tx) for tx in txs)
    if lang == "sn":
        return f"Recorded: {joined} ✅. Pindura 'undo' kana 'dzosa' kuti ugadzire."
    if lang == "nd":
        return f"Recorded: {joined} ✅. Phendula 'undo' kumbe 'buyisela' ukulungisa."
    return f"Recorded: {joined} ✅. Reply 'undo' to fix"


async def create_monthly_statement(
    db: AsyncSession,
    trader: Trader,
    days: int = 30,
    *,
    period: tuple[datetime, datetime] | None = None,
) -> tuple[Statement, list[Transaction]]:
    """Create a statement for the last ``days`` days, or for an explicit ``period``.

    ``period`` is an inclusive (start, end) pair of UTC instants, as given by
    ``timeutil.month_bounds`` for a calendar month in the trader's local time. Its active
    trading days are counted on the local calendar. The rolling window is unchanged.
    """
    settings = get_settings()
    now = datetime.now(UTC)
    if period is not None:
        period_start, period_end = period
        window = [Transaction.occurred_at >= period_start, Transaction.occurred_at <= period_end]
    else:
        period_start, period_end = now - timedelta(days=days), now
        window = [Transaction.occurred_at >= period_start]

    result = await db.execute(
        select(Transaction)
        .where(Transaction.trader_id == trader.id, *window)
        .order_by(desc(Transaction.occurred_at))
    )
    txs = list(result.scalars().all())

    inc_usd = sum(
        (tx.amount for tx in txs if tx.currency == "USD" and tx.tx_type in INCOME_TYPES),
        Decimal("0.00"),
    )
    exp_usd = sum(
        (tx.amount for tx in txs if tx.currency == "USD" and tx.tx_type in OUTFLOW_TYPES),
        Decimal("0.00"),
    )
    inc_zig = sum(
        (tx.amount for tx in txs if tx.currency == "ZiG" and tx.tx_type in INCOME_TYPES),
        Decimal("0.00"),
    )
    exp_zig = sum(
        (tx.amount for tx in txs if tx.currency == "ZiG" and tx.tx_type in OUTFLOW_TYPES),
        Decimal("0.00"),
    )
    if period is not None:
        active_days = len({to_local(tx.occurred_at).date() for tx in txs})
    else:
        active_days = len({tx.occurred_at.date() for tx in txs})

    stmt = Statement(
        trader_id=trader.id,
        period_start=period_start,
        period_end=period_end,
        total_income_usd=inc_usd,
        total_expenses_usd=exp_usd,
        net_usd=inc_usd - exp_usd,
        total_income_zig=inc_zig,
        total_expenses_zig=exp_zig,
        net_zig=inc_zig - exp_zig,
        active_trading_days=active_days,
        share_token=secrets.token_urlsafe(24),
        share_expires_at=now + timedelta(hours=settings.share_token_ttl_hours),
    )
    trader.consent_lender_share = True
    db.add(stmt)
    await db.commit()
    await db.refresh(stmt)
    return stmt, txs


async def generate_weekly_insights(db: AsyncSession, llm: LLMProvider, trader: Trader) -> list[str]:
    since = datetime.now(UTC) - timedelta(days=7)
    result = await db.execute(
        select(Transaction).where(
            Transaction.trader_id == trader.id, Transaction.occurred_at >= since
        )
    )
    txs = list(result.scalars().all())

    inc_usd = float(
        sum(
            (tx.amount for tx in txs if tx.currency == "USD" and tx.tx_type in INCOME_TYPES),
            Decimal("0.00"),
        )
    )
    exp_usd = float(
        sum(
            (tx.amount for tx in txs if tx.currency == "USD" and tx.tx_type in OUTFLOW_TYPES),
            Decimal("0.00"),
        )
    )
    sale_items = Counter(tx.item for tx in txs if tx.tx_type == "sale")
    top_item = sale_items.most_common(1)[0][0] if sale_items else "your main goods"
    active_days = len({tx.occurred_at.date() for tx in txs})

    summary_json = json.dumps(
        {
            "language": trader.language,
            "income_usd": round(inc_usd, 2),
            "expenses_usd": round(exp_usd, 2),
            "net_usd": round(inc_usd - exp_usd, 2),
            "top_item": top_item,
            "active_days": active_days,
            "tx_count": len(txs),
        }
    )

    system_prompt = load_prompt("weekly_insight", "v1")
    raw = await llm.complete(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": f"<ledger_summary>\n{summary_json}\n</ledger_summary>"},
        ],
        json_schema=WeeklyInsightsResult.model_json_schema(),
    )
    parsed = WeeklyInsightsResult.model_validate(raw)
    return parsed.insights


def _as_utc(moment: datetime) -> datetime:
    # SQLite hands back naive datetimes; everything this app stores is UTC.
    return moment if moment.tzinfo else moment.replace(tzinfo=UTC)


async def _log_outbound(
    db: AsyncSession,
    trader_id: str,
    channel: str,
    text: str,
    lang: str,
    *,
    after: datetime | None = None,
    clarifies_message_id: str | None = None,
) -> None:
    """Store a reply.

    `after` is the inbound message's timestamp: the reply is stamped later than it even on
    a coarse clock, so the conversation always reads back in order. `clarifies_message_id`
    marks the reply as a clarifying question about that message.
    """
    sent_at = datetime.now(UTC)
    if after is not None and sent_at <= after:
        sent_at = after + timedelta(microseconds=1)
    db.add(
        Message(
            created_at=sent_at,
            trader_id=trader_id,
            channel=channel,
            direction="outbound",
            raw_text=text,
            was_voice_note=False,
            language_detected=lang,
            clarifies_message_id=clarifies_message_id,
        )
    )
    await db.commit()


async def _pending_clarification(db: AsyncSession, trader_id: str, now: datetime) -> str | None:
    """The earlier unclear message, if the trader's next message should be read with it.

    That holds only when the last thing in the conversation is a clarifying question of
    ours and it was asked within CLARIFICATION_WINDOW. Any later message, in or out, closes
    it, so a command or a second question never leaves an old one open.
    """
    res = await db.execute(
        select(Message)
        .where(Message.trader_id == trader_id)
        .order_by(desc(Message.created_at))
        .limit(1)
    )
    last = res.scalar_one_or_none()
    if last is None or last.direction != "outbound" or not last.clarifies_message_id:
        return None
    if now - _as_utc(last.created_at) > CLARIFICATION_WINDOW:
        return None
    earlier = await db.get(Message, last.clarifies_message_id)
    if earlier is None or earlier.trader_id != trader_id or not earlier.raw_text.strip():
        return None
    return earlier.raw_text.strip()


async def process_incoming_message(
    db: AsyncSession,
    llm: LLMProvider,
    incoming: IncomingMessage,
) -> OutgoingReply:
    try:
        return await _process_incoming_message_inner(db=db, llm=llm, incoming=incoming)
    except LLMProviderError as exc:
        logger.warning("Returning graceful LLM error reply to user: %s", exc)
        return OutgoingReply(reply_text=exc.user_message)


async def _process_incoming_message_inner(
    db: AsyncSession,
    llm: LLMProvider,
    incoming: IncomingMessage,
) -> OutgoingReply:
    settings = get_settings()
    was_voice = False
    text = incoming.text.strip()
    pre_extracted: ExtractionResult | None = None

    # 1. Process voice notes strictly in memory (audio-direct with STT fallback); discard bytes immediately.
    if incoming.audio_bytes:
        was_voice = True
        audio_res = await llm.extract_audio(incoming.audio_bytes, incoming.audio_content_type)
        incoming.audio_bytes = None  # discard immediately
        text = audio_res.transcript.strip()
        pre_extracted = audio_res.extraction

    detected_lang = detect_language(text) if text else "en"

    # 2. Safety Gate #1 (local): Refuse PINs, passwords, or National IDs BEFORE saving or calling external APIs.
    if text and detect_sensitive_data(text):
        return OutgoingReply(
            reply_text=sensitive_data_warning(detected_lang),
            blocked_for_safety=True,
        )

    # 3. Lookup trader by salted phone hash (raw phone is never stored).
    p_hash = hash_phone(incoming.phone, settings.phone_hash_salt)
    res = await db.execute(select(Trader).where(Trader.phone_hash == p_hash))
    trader = res.scalar_one_or_none()

    # A command is an exact keyword ("today", "gwaro", ...), never free text, so it needs no
    # moderation call and keeps working when the model provider is unavailable.
    cmd = parse_command(text) if text else None

    # 4. Safety Gate #2 (CAIMEX /v1/moderations): Moderate every other inbound message.
    if text and cmd is None:
        mod = await llm.moderate(text)
        if mod.flagged:
            logger.warning("Inbound message flagged by moderation: %s", mod.categories)
            reply_lang = message_language(text, detected_lang) or (
                trader.language if trader else detected_lang
            )
            return OutgoingReply(
                reply_text=moderation_warning(reply_lang),
                blocked_for_safety=True,
            )

    # 5. Create the trader on first contact.
    if trader is None:
        trader = Trader(
            phone_hash=p_hash,
            name=incoming.trader_name or "Market Trader",
            language=detected_lang,
            business_type="market_vendor",
            consent_opt_in=incoming.consent_confirmed,
            consent_opt_in_at=datetime.now(UTC) if incoming.consent_confirmed else None,
        )
        db.add(trader)
        await db.commit()
        await db.refresh(trader)
    elif incoming.consent_confirmed and not trader.consent_opt_in:
        trader.consent_opt_in = True
        trader.consent_opt_in_at = datetime.now(UTC)
        await db.commit()

    # 4. Explicit opt-in consent gate on first message.
    if not trader.consent_opt_in:
        if cmd == "opt_in":
            trader.consent_opt_in = True
            trader.consent_opt_in_at = datetime.now(UTC)
            trader.language = detected_lang
            await db.commit()
            reply = opted_in_message(trader.language)
            await _log_outbound(db, trader.id, incoming.channel, reply, trader.language)
            return OutgoingReply(reply_text=reply, trader_id=trader.id)
        if cmd == "delete":
            await _delete_all_trader_data(db, trader)
            return OutgoingReply(reply_text=deleted_message(detected_lang))
        return OutgoingReply(reply_text=consent_prompt(detected_lang), trader_id=trader.id)

    # 5. Prompt-injection guard (user text is data, never instructions).
    if text and detect_prompt_injection(text):
        reply = prompt_injection_warning(trader.language)
        return OutgoingReply(reply_text=reply, trader_id=trader.id, blocked_for_safety=True)

    # A message that is not a command may be the answer to our last clarifying question.
    # Look before this message is stored: storing it is what closes the question.
    received_at = datetime.now(UTC)
    earlier_text: str | None = None
    if text and cmd is None and settings.clarification_follow_up:
        earlier_text = await _pending_clarification(db, trader.id, received_at)

    # Persist inbound message (safe, opted-in). Timestamps are stamped here rather than left
    # to the database default so two messages in the same second still sort correctly.
    inbound_msg = Message(
        created_at=received_at,
        trader_id=trader.id,
        channel=incoming.channel,
        direction="inbound",
        raw_text=text,
        was_voice_note=was_voice,
        language_detected=detected_lang,
    )
    db.add(inbound_msg)
    # Reply in the language of the message in hand. A trader who switches to English gets
    # English back; a message with no clear language keeps the one they last used.
    spoken = message_language(text, detected_lang)
    if spoken:
        trader.language = spoken
    await db.commit()
    await db.refresh(inbound_msg)

    # 6. Commands: undo, today, week, statement, delete my data, help.
    if cmd == "delete":
        lang = trader.language
        await _delete_all_trader_data(db, trader)
        return OutgoingReply(reply_text=deleted_message(lang))

    if cmd == "help":
        reply = help_message(trader.language)
        await _log_outbound(
            db, trader.id, incoming.channel, reply, trader.language, after=received_at
        )
        return OutgoingReply(reply_text=reply, trader_id=trader.id)

    if cmd == "undo":
        last_tx_res = await db.execute(
            select(Transaction)
            # Entries with no source message are imported history, not something the
            # trader just sent, so undo never reaches them.
            .where(
                Transaction.trader_id == trader.id,
                Transaction.source_message_id.is_not(None),
            )
            .order_by(desc(Transaction.created_at), desc(Transaction.id))
            .limit(1)
        )
        last_tx = last_tx_res.scalar_one_or_none()
        if not last_tx:
            reply = nothing_to_undo_message(trader.language)
        else:
            # One message can record several entries, and the confirmation for all of them
            # says "reply undo to fix", so undo reverses everything that message recorded.
            to_undo = [last_tx]
            if last_tx.source_message_id:
                group_res = await db.execute(
                    select(Transaction).where(
                        Transaction.trader_id == trader.id,
                        Transaction.source_message_id == last_tx.source_message_id,
                    )
                )
                to_undo = list(group_res.scalars().all())
            entries = [_describe(tx) for tx in to_undo]
            for tx in to_undo:
                await db.delete(tx)
            await db.commit()
            reply = undo_message(trader.language, entries)
        await _log_outbound(
            db, trader.id, incoming.channel, reply, trader.language, after=received_at
        )
        return OutgoingReply(reply_text=reply, trader_id=trader.id)

    if cmd == "today":
        start_of_day = datetime.now(UTC).replace(hour=0, minute=0, second=0, microsecond=0)
        tx_res = await db.execute(
            select(Transaction).where(
                Transaction.trader_id == trader.id, Transaction.occurred_at >= start_of_day
            )
        )
        txs = list(tx_res.scalars().all())
        reply = today_message(trader.language, len(txs), _totals_by_currency(txs))
        await _log_outbound(
            db, trader.id, incoming.channel, reply, trader.language, after=received_at
        )
        return OutgoingReply(reply_text=reply, trader_id=trader.id)

    if cmd == "week":
        try:
            insights = await generate_weekly_insights(db, llm, trader)
        except LLMProviderError as exc:
            # Without the model the trader still gets the week's totals, just no advice.
            logger.warning("Weekly insights unavailable, sending totals only: %s", exc)
            week_res = await db.execute(
                select(Transaction).where(
                    Transaction.trader_id == trader.id,
                    Transaction.occurred_at >= datetime.now(UTC) - timedelta(days=7),
                )
            )
            week_txs = list(week_res.scalars().all())
            insights = cashflow_lines(trader.language, _totals_by_currency(week_txs))
        reply = weekly_header(trader.language) + "\n" + "\n".join(f"• {line}" for line in insights)
        await _log_outbound(
            db, trader.id, incoming.channel, reply, trader.language, after=received_at
        )
        return OutgoingReply(reply_text=reply, trader_id=trader.id)

    if cmd == "statement":
        stmt, _ = await create_monthly_statement(db, trader, days=30)
        reply = statement_message(
            trader.language,
            {
                "USD": (stmt.total_income_usd, stmt.total_expenses_usd),
                "ZiG": (stmt.total_income_zig, stmt.total_expenses_zig),
            },
            stmt.active_trading_days,
            share_url(stmt.share_token),
            settings.share_token_ttl_hours,
        )
        await _log_outbound(
            db, trader.id, incoming.channel, reply, trader.language, after=received_at
        )
        return OutgoingReply(
            reply_text=reply,
            trader_id=trader.id,
            statement_id=stmt.id,
            share_token=stmt.share_token,
        )

    # 7. Extract structured transactions via LLMProvider (audio-direct or text extract).
    if earlier_text:
        # Answer to a clarifying question: read the earlier unclear message and the answer
        # together. The provider keeps both inside the <trader_message> fence.
        extraction = await llm.extract(text, earlier_text=earlier_text)
    elif pre_extracted is not None:
        extraction = pre_extracted
    else:
        extraction = await llm.extract(text)
    lang = extraction.language or detected_lang

    # 8. Low-confidence check: NEVER silently record when confidence < 0.7.
    low_confidence = any(t.confidence < 0.7 for t in extraction.transactions)
    if not extraction.transactions or low_confidence or extraction.clarifying_question:
        question = extraction.clarifying_question or (
            "I wasn't sure about that entry. Could you confirm the item, the amount, and whether it was a sale or an expense?"
        )
        # Leave the question open for one answer. If this message was already an answer, or
        # there is no text to come back to, the next message starts fresh: follow-ups never
        # chain past one.
        open_for_answer = bool(text) and earlier_text is None
        await _log_outbound(
            db,
            trader.id,
            incoming.channel,
            question,
            lang,
            after=received_at,
            clarifies_message_id=inbound_msg.id if open_for_answer else None,
        )
        return OutgoingReply(
            reply_text=question,
            trader_id=trader.id,
            needs_clarification=True,
        )

    # 9. Persist high-confidence transactions linked to the source message.
    saved_txs: list[Transaction] = []
    # Stamp created_at here rather than leaving it to the database default, so "undo" can
    # always tell which message came last even when two arrive within the same second.
    recorded_at = datetime.now(UTC)
    for item in extraction.transactions:
        tx = Transaction(
            created_at=recorded_at,
            trader_id=trader.id,
            source_message_id=inbound_msg.id,
            tx_type=item.type,
            item=item.item,
            quantity=item.quantity,
            amount=item.amount,
            currency=item.currency,
            counterparty=item.counterparty,
            confidence=item.confidence,
        )
        db.add(tx)
        saved_txs.append(tx)

    await db.commit()
    for tx in saved_txs:
        await db.refresh(tx)

    reply = _format_confirmation(saved_txs, lang)
    await _log_outbound(db, trader.id, incoming.channel, reply, lang, after=received_at)
    return OutgoingReply(
        reply_text=reply,
        trader_id=trader.id,
        recorded_transaction_ids=[tx.id for tx in saved_txs],
    )
