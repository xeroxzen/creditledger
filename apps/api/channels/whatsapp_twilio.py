"""Twilio WhatsApp webhook.

Twilio waits 15 seconds for a webhook to answer. A reply ready within
``REPLY_BUDGET_SECONDS`` goes back inline as TwiML; anything slower (a long voice note,
a slow model) keeps running after the webhook has answered with empty TwiML, and its
reply is sent through the Twilio REST API instead.
"""

import asyncio
import base64
import hashlib
import hmac
import logging
from collections.abc import Callable, Iterable
from contextlib import AbstractAsyncContextManager
from html import escape
from urllib.parse import urlsplit

import httpx
from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from channels.flow import handle_message
from config import get_settings
from database import AsyncSessionLocal
from llm import get_llm_provider
from llm.base import LLMProvider
from services.commands import processing_error_message
from services.ledger import IncomingMessage

logger = logging.getLogger("creditledger.whatsapp")

router = APIRouter(prefix="/channels/whatsapp", tags=["channels:whatsapp"])

REPLY_BUDGET_SECONDS = 10.0
MEDIA_HOST = "api.twilio.com"
MAX_MEDIA_BYTES = 16 * 1024 * 1024  # WhatsApp's own limit for audio
TWILIO_API = "https://api.twilio.com/2010-04-01"

SessionFactory = Callable[[], AbstractAsyncContextManager[AsyncSession]]

# Replies still being worked on after the webhook answered. Holding a reference keeps
# the tasks from being garbage-collected mid-flight.
_late_replies: set[asyncio.Task[None]] = set()


def get_session_factory() -> SessionFactory:
    """The reply can outlive the request, so it opens its own session rather than
    borrowing the request-scoped one."""
    return AsyncSessionLocal


def twilio_signature(auth_token: str, url: str, params: Iterable[tuple[str, str]]) -> str:
    """X-Twilio-Signature for a form POST: HMAC-SHA1 over the URL followed by every
    parameter name and value, sorted by name and then value."""
    payload = url + "".join(name + value for name, value in sorted(set(params)))
    digest = hmac.new(auth_token.encode("utf-8"), payload.encode("utf-8"), hashlib.sha1).digest()
    return base64.b64encode(digest).decode("ascii")


def _public_url(request: Request) -> str:
    """The URL Twilio was configured with. Behind a proxy request.url has the wrong
    scheme and host, so the public base URL is used instead."""
    base = get_settings().public_base_url.rstrip("/")
    query = f"?{request.url.query}" if request.url.query else ""
    return f"{base}{request.url.path}{query}"


def _check_signature(request: Request, params: list[tuple[str, str]]) -> None:
    settings = get_settings()
    if not settings.twilio_auth_token:
        if settings.app_env == "production":
            logger.error("TWILIO_AUTH_TOKEN is not set; refusing unsigned webhook in production")
            raise HTTPException(status_code=403, detail="Webhook signature cannot be checked")
        logger.warning("TWILIO_AUTH_TOKEN is not set; skipping webhook signature check")
        return
    expected = twilio_signature(settings.twilio_auth_token, _public_url(request), params)
    given = request.headers.get("X-Twilio-Signature", "")
    if not hmac.compare_digest(expected, given):
        logger.warning("Rejected WhatsApp webhook with a bad X-Twilio-Signature")
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")


def _twiml(message: str) -> Response:
    body = f"<Message>{escape(message)}</Message>" if message else ""
    xml = f'<?xml version="1.0" encoding="UTF-8"?><Response>{body}</Response>'
    return Response(content=xml, media_type="application/xml")


def _twilio_auth() -> tuple[str, str] | None:
    settings = get_settings()
    if settings.twilio_account_sid and settings.twilio_auth_token:
        return (settings.twilio_account_sid, settings.twilio_auth_token)
    return None


async def fetch_twilio_media(url: str) -> bytes:
    """Download a voice note. Twilio credentials are only ever sent to Twilio itself."""
    parts = urlsplit(url)
    if parts.scheme != "https" or parts.hostname != MEDIA_HOST:
        raise ValueError(f"refusing to fetch media from {parts.hostname!r}")
    # httpx drops the Authorization header when the redirect leaves api.twilio.com.
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        resp = await client.get(url, auth=_twilio_auth())
        resp.raise_for_status()
    if len(resp.content) > MAX_MEDIA_BYTES:
        raise ValueError(f"voice note is {len(resp.content)} bytes, over the limit")
    return resp.content


async def send_whatsapp(to: str, body: str) -> None:
    """Send a message through the Twilio REST API."""
    settings = get_settings()
    auth = _twilio_auth()
    if auth is None:
        logger.error("Cannot send a late WhatsApp reply: Twilio credentials are not set")
        return
    url = f"{TWILIO_API}/Accounts/{settings.twilio_account_sid}/Messages.json"
    data = {"From": settings.twilio_whatsapp_number, "To": to, "Body": body}
    async with httpx.AsyncClient(timeout=15.0) as client:
        resp = await client.post(url, data=data, auth=auth)
    if resp.is_error:
        logger.error("Twilio send failed with HTTP %s: %s", resp.status_code, resp.text[:300])


async def _reply_for(
    form: dict[str, str], llm: LLMProvider, session_factory: SessionFactory
) -> str:
    """The reply text for one inbound message. Never raises: a failure becomes an apology,
    so the trader always hears back."""
    try:
        audio_bytes: bytes | None = None
        content_type = form.get("MediaContentType0") or "audio/ogg"
        media_url = form.get("MediaUrl0")
        if int(form.get("NumMedia") or 0) > 0 and media_url and content_type.startswith("audio/"):
            audio_bytes = await fetch_twilio_media(media_url)

        incoming = IncomingMessage(
            phone=form["From"],
            channel="whatsapp",
            text=form.get("Body", ""),
            audio_bytes=audio_bytes,
            audio_content_type=content_type,
            trader_name=form.get("ProfileName"),
            consent_confirmed=False,
        )
        async with session_factory() as db:
            out = await handle_message(db=db, llm=llm, incoming=incoming)
        return out.reply_text
    except Exception:
        logger.exception("Failed to handle an inbound WhatsApp message")
        return processing_error_message()


async def _deliver_late(task: asyncio.Task[str], to: str) -> None:
    reply = await task
    if not reply:
        return
    try:
        await send_whatsapp(to, reply)
    except httpx.HTTPError:
        logger.exception("Twilio send failed")


@router.post("/webhook")
async def twilio_whatsapp_webhook(
    request: Request,
    llm: LLMProvider = Depends(get_llm_provider),
    session_factory: SessionFactory = Depends(get_session_factory),
) -> Response:
    """Twilio WhatsApp webhook for text messages and voice notes."""
    raw = await request.form()
    params = [(name, value) for name, value in raw.multi_items() if isinstance(value, str)]
    _check_signature(request, params)
    form = dict(params)
    if not form.get("From"):
        raise HTTPException(status_code=422, detail="Missing From")

    task = asyncio.create_task(_reply_for(form, llm, session_factory))
    done, _ = await asyncio.wait({task}, timeout=REPLY_BUDGET_SECONDS)
    if task in done:
        return _twiml(task.result())

    logger.info(
        "Reply is taking longer than %ss; it will be sent via the REST API", REPLY_BUDGET_SECONDS
    )
    late = asyncio.create_task(_deliver_late(task, form["From"]))
    _late_replies.add(late)
    late.add_done_callback(_late_replies.discard)
    return _twiml("")
