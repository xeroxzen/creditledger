import logging
from html import escape
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, Form, HTTPException, Request, Response
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import get_db
from llm import get_llm_provider
from llm.base import LLMProvider
from services.ledger import IncomingMessage, process_incoming_message
from services.safety import is_valid_twilio_signature

logger = logging.getLogger("creditledger.whatsapp")

router = APIRouter(prefix="/channels/whatsapp", tags=["channels:whatsapp"])


TWILIO_MEDIA_HOSTS = ("twilio.com", "twiliocdn.com")
MAX_AUDIO_BYTES = 16 * 1024 * 1024  # WhatsApp's own limit for audio


def _is_twilio_media_url(url: str) -> bool:
    parsed = urlparse(url)
    host = (parsed.hostname or "").lower()
    return parsed.scheme == "https" and any(
        host == allowed or host.endswith(f".{allowed}") for allowed in TWILIO_MEDIA_HOSTS
    )


async def _fetch_twilio_media(url: str) -> bytes:
    # The media URL arrives in the request body. Only ever fetch it from Twilio, so a forged
    # request cannot make this server call an arbitrary address or hand it our credentials.
    if not _is_twilio_media_url(url):
        raise HTTPException(status_code=400, detail="Media URL is not a Twilio address")
    settings = get_settings()
    auth = (
        (settings.twilio_account_sid, settings.twilio_auth_token)
        if settings.twilio_account_sid and settings.twilio_auth_token
        else None
    )
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        resp = await client.get(url, auth=auth)
        resp.raise_for_status()
        if len(resp.content) > MAX_AUDIO_BYTES:
            raise HTTPException(status_code=413, detail="Voice note is too large")
        return resp.content


def _twiml(message: str) -> Response:
    xml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{escape(message)}</Message></Response>'
    return Response(content=xml, media_type="application/xml")


async def verify_twilio_request(request: Request) -> None:
    """Reject webhook calls that Twilio did not sign.

    Without this, anyone who knows the URL could post ledger entries as any phone number.
    With no auth token configured the check is skipped in development only, so the local
    demo and the test suite work without Twilio credentials; anywhere else it fails closed.
    """
    settings = get_settings()
    if not settings.twilio_auth_token:
        if settings.app_env == "development":
            return
        raise HTTPException(status_code=503, detail="WhatsApp webhook is not configured")

    form = await request.form()
    params = {key: value for key, value in form.items() if isinstance(value, str)}
    # Twilio signs the public URL it called, which behind a proxy or tunnel is not the URL
    # this process sees.
    url = settings.public_base_url.rstrip("/") + request.url.path
    if request.url.query:
        url += f"?{request.url.query}"
    if not is_valid_twilio_signature(
        settings.twilio_auth_token, url, params, request.headers.get("X-Twilio-Signature")
    ):
        # The usual cause in setup is PUBLIC_BASE_URL not matching the URL given to Twilio.
        logger.warning("Rejected WhatsApp webhook: signature did not match for URL %s", url)
        raise HTTPException(status_code=403, detail="Invalid Twilio signature")


@router.post("/webhook", dependencies=[Depends(verify_twilio_request)])
async def twilio_whatsapp_webhook(
    From: str = Form(...),
    Body: str = Form(default=""),
    NumMedia: int = Form(default=0),
    MediaUrl0: str | None = Form(default=None),
    MediaContentType0: str | None = Form(default=None),
    ProfileName: str | None = Form(default=None),
    db: AsyncSession = Depends(get_db),
    llm: LLMProvider = Depends(get_llm_provider),
) -> Response:
    """Twilio WhatsApp Sandbox webhook supporting both text and voice note media URLs."""
    audio_bytes: bytes | None = None
    content_type = MediaContentType0 or "audio/ogg"

    if NumMedia > 0 and MediaUrl0 and content_type.startswith("audio/"):
        audio_bytes = await _fetch_twilio_media(MediaUrl0)

    incoming = IncomingMessage(
        phone=From,
        channel="whatsapp",
        text=Body,
        audio_bytes=audio_bytes,
        audio_content_type=content_type,
        trader_name=ProfileName,
        consent_confirmed=False,
    )
    reply = await process_incoming_message(db=db, llm=llm, incoming=incoming)
    return _twiml(reply.reply_text)
