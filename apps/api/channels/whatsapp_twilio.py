from html import escape

import httpx
from fastapi import APIRouter, Depends, Form, Response
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from database import get_db
from llm import get_llm_provider
from llm.base import LLMProvider
from services.ledger import IncomingMessage, process_incoming_message

router = APIRouter(prefix="/channels/whatsapp", tags=["channels:whatsapp"])


async def _fetch_twilio_media(url: str) -> bytes:
    settings = get_settings()
    auth = (
        (settings.twilio_account_sid, settings.twilio_auth_token)
        if settings.twilio_account_sid and settings.twilio_auth_token
        else None
    )
    async with httpx.AsyncClient(timeout=20.0, follow_redirects=True) as client:
        resp = await client.get(url, auth=auth)
        resp.raise_for_status()
        return resp.content


def _twiml(message: str) -> Response:
    xml = f'<?xml version="1.0" encoding="UTF-8"?><Response><Message>{escape(message)}</Message></Response>'
    return Response(content=xml, media_type="application/xml")


@router.post("/webhook")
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
