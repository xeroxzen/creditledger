"""The conversation layer every channel (WhatsApp, WebChat) goes through.

It handles what must happen before a message reaches the ledger pipeline: rate limits,
the sensitive-data gate, the reply-language command and the two-step "delete my data".
Everything else (consent, bookkeeping commands, extraction) is passed on to
``services.ledger.process_incoming_message``.
"""

import logging
from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from llm.base import LLMProvider
from llm.mock import detect_language
from models import Trader
from services.commands import (
    consent_prompt,
    delete_cancelled_message,
    delete_confirm_message,
    delete_demo_disabled_message,
    deleted_message,
    is_confirmation,
    is_decline,
    language_set_message,
    language_usage_message,
    message_language,
    parse_command,
    parse_language_command,
    pending_deletions,
    rate_limited_message,
)
from services.ledger import (
    IncomingMessage,
    OutgoingReply,
    process_incoming_message,
)
from services.ledger import _delete_all_trader_data as delete_all_trader_data
from services.safety import (
    detect_sensitive_data,
    hash_phone,
    rate_limiter,
    sensitive_data_warning,
)

logger = logging.getLogger("creditledger.flow")


async def _find_trader(db: AsyncSession, phone_hash: str) -> Trader | None:
    res = await db.execute(select(Trader).where(Trader.phone_hash == phone_hash))
    return res.scalar_one_or_none()


def _new_trader(phone_hash: str, incoming: IncomingMessage) -> Trader:
    """A trader as the ledger pipeline would create one, for a first message it never sees."""
    return Trader(
        phone_hash=phone_hash,
        name=incoming.trader_name or "Market Trader",
        business_type="market_vendor",
        consent_opt_in=incoming.consent_confirmed,
        consent_opt_in_at=datetime.now(UTC) if incoming.consent_confirmed else None,
    )


def _reply_language(text: str, trader: Trader | None) -> str:
    detected = detect_language(text) if text else "en"
    spoken = message_language(text, detected) if text else None
    if spoken:
        return spoken
    return trader.language if trader else detected


async def handle_message(
    db: AsyncSession, llm: LLMProvider, incoming: IncomingMessage
) -> OutgoingReply:
    settings = get_settings()
    phone_hash = hash_phone(incoming.phone, settings.phone_hash_salt)
    text = incoming.text.strip()
    trader = await _find_trader(db, phone_hash)
    lang = _reply_language(text, trader)
    trader_id = trader.id if trader else None

    # Only WhatsApp numbers are real (Twilio vouches for them). WebChat is the demo
    # simulator: its phone is whatever the client sends, and the public demo page shares
    # one number between every visitor, so a per-phone limit there protects nothing.
    if incoming.channel == "whatsapp" and not rate_limiter.allow(phone_hash):
        logger.warning("Rate limit hit for trader %s", trader_id or "<new>")
        return OutgoingReply(rate_limited_message(lang), trader_id, blocked_for_safety=True)

    # Nothing below may see a PIN, password or ID number: no state change, no LLM call.
    if text and detect_sensitive_data(text):
        # Whatever was pending, a message like this is not a yes.
        pending_deletions.pop(phone_hash)
        return OutgoingReply(sensitive_data_warning(lang), trader_id, blocked_for_safety=True)

    if pending_deletions.pop(phone_hash) and trader is not None:
        if is_confirmation(text):
            await delete_all_trader_data(db, trader)
            return OutgoingReply(deleted_message(lang))
        if is_decline(text):
            return OutgoingReply(delete_cancelled_message(lang), trader_id)
        # Anything else cancels the delete and is handled as a normal message.

    chosen = parse_language_command(text) if text else None
    if chosen is not None:
        if not chosen:
            return OutgoingReply(language_usage_message(lang), trader_id)
        if trader is None:
            trader = _new_trader(phone_hash, incoming)
            db.add(trader)
        trader.language = chosen
        await db.commit()
        if not trader.consent_opt_in:
            return OutgoingReply(consent_prompt(chosen), trader.id)
        return OutgoingReply(language_set_message(chosen), trader.id)

    if trader is not None and parse_command(text) == "delete":
        # The public demo page chats as the demo trader, so any visitor could wipe it.
        if incoming.channel == "webchat" and settings.app_env == "production":
            return OutgoingReply(delete_demo_disabled_message(lang), trader_id)
        pending_deletions.add(phone_hash)
        return OutgoingReply(delete_confirm_message(lang), trader_id)

    return await process_incoming_message(db=db, llm=llm, incoming=incoming)
