from fastapi import APIRouter, Depends, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from llm import get_llm_provider
from llm.base import LLMProvider
from services.ledger import IncomingMessage, process_incoming_message

router = APIRouter(prefix="/channels/webchat", tags=["channels:webchat"])


class WebChatRequest(BaseModel):
    phone: str = Field(default="+263771000001", min_length=3, max_length=40)
    text: str = Field(min_length=1, max_length=2000)
    trader_name: str | None = Field(default="Mai Chipo")
    consent_accepted: bool = Field(default=True)


class WebChatResponse(BaseModel):
    reply: str
    trader_id: str | None = None
    recorded_transaction_ids: list[str] = Field(default_factory=list)
    statement_id: str | None = None
    share_token: str | None = None
    blocked_for_safety: bool = False
    needs_clarification: bool = False


@router.post("", response_model=WebChatResponse)
@router.post("/messages", response_model=WebChatResponse)
async def webchat_message(
    payload: WebChatRequest,
    db: AsyncSession = Depends(get_db),
    llm: LLMProvider = Depends(get_llm_provider),
) -> WebChatResponse:
    """First-class WebChat simulator endpoint using the exact same pipeline as WhatsApp."""
    incoming = IncomingMessage(
        phone=payload.phone,
        channel="webchat",
        text=payload.text,
        trader_name=payload.trader_name,
        consent_confirmed=payload.consent_accepted,
    )
    out = await process_incoming_message(db=db, llm=llm, incoming=incoming)
    return WebChatResponse(
        reply=out.reply_text,
        trader_id=out.trader_id,
        recorded_transaction_ids=out.recorded_transaction_ids,
        statement_id=out.statement_id,
        share_token=out.share_token,
        blocked_for_safety=out.blocked_for_safety,
        needs_clarification=out.needs_clarification,
    )


@router.post("/voice", response_model=WebChatResponse)
async def webchat_voice_note(
    audio: UploadFile = File(...),
    phone: str = Form(default="+263771000001"),
    trader_name: str = Form(default="Mai Chipo"),
    consent_accepted: bool = Form(default=True),
    db: AsyncSession = Depends(get_db),
    llm: LLMProvider = Depends(get_llm_provider),
) -> WebChatResponse:
    """Simulate a WhatsApp voice note upload in WebChat; audio is transcribed in memory and discarded."""
    audio_bytes = await audio.read()
    incoming = IncomingMessage(
        phone=phone,
        channel="webchat",
        text="",
        audio_bytes=audio_bytes,
        audio_content_type=audio.content_type or "audio/ogg",
        trader_name=trader_name,
        consent_confirmed=consent_accepted,
    )
    out = await process_incoming_message(db=db, llm=llm, incoming=incoming)
    return WebChatResponse(
        reply=out.reply_text,
        trader_id=out.trader_id,
        recorded_transaction_ids=out.recorded_transaction_ids,
        statement_id=out.statement_id,
        share_token=out.share_token,
        blocked_for_safety=out.blocked_for_safety,
        needs_clarification=out.needs_clarification,
    )
