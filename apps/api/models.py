from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    String,
    Text,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from database import Base


class Trader(Base):
    __tablename__ = "traders"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    phone_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    name: Mapped[str] = mapped_column(String(120), default="Trader")
    language: Mapped[str] = mapped_column(String(10), default="en")  # en | sn | nd
    business_type: Mapped[str] = mapped_column(String(80), default="market_vendor")
    consent_opt_in: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    consent_opt_in_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )
    consent_lender_share: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    messages: Mapped[list[Message]] = relationship(
        back_populates="trader", cascade="all, delete-orphan"
    )
    transactions: Mapped[list[Transaction]] = relationship(
        back_populates="trader", cascade="all, delete-orphan"
    )
    statements: Mapped[list[Statement]] = relationship(
        back_populates="trader", cascade="all, delete-orphan"
    )


class Message(Base):
    __tablename__ = "messages"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    trader_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("traders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    channel: Mapped[str] = mapped_column(String(32), nullable=False)  # whatsapp | webchat
    direction: Mapped[str] = mapped_column(String(16), nullable=False)  # inbound | outbound
    raw_text: Mapped[str] = mapped_column(Text, nullable=False)
    was_voice_note: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    language_detected: Mapped[str] = mapped_column(String(10), default="en")
    # Set only on an outbound clarifying question: the inbound message it asks about. The
    # trader's next message is read together with that one (see services/ledger.py).
    clarifies_message_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey(
            "messages.id",
            ondelete="SET NULL",
            name="fk_messages_clarifies_message_id_messages",
        ),
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    trader: Mapped[Trader] = relationship(back_populates="messages")
    transactions: Mapped[list[Transaction]] = relationship(back_populates="source_message")


class Transaction(Base):
    __tablename__ = "transactions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    trader_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("traders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    source_message_id: Mapped[str | None] = mapped_column(
        String(36), ForeignKey("messages.id", ondelete="SET NULL"), nullable=True
    )
    tx_type: Mapped[str] = mapped_column(
        String(20), nullable=False
    )  # sale | purchase | expense | loan_in | loan_out
    item: Mapped[str] = mapped_column(String(160), nullable=False)
    quantity: Mapped[float | None] = mapped_column(Float, nullable=True)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="USD", nullable=False)  # USD | ZiG
    counterparty: Mapped[str | None] = mapped_column(String(120), nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=1.0, nullable=False)
    is_edited: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), index=True, nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    trader: Mapped[Trader] = relationship(back_populates="transactions")
    source_message: Mapped[Message | None] = relationship(back_populates="transactions")


class Statement(Base):
    __tablename__ = "statements"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    trader_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("traders.id", ondelete="CASCADE"), index=True, nullable=False
    )
    period_start: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    period_end: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    total_income_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    total_expenses_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    net_usd: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    total_income_zig: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    total_expenses_zig: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    net_zig: Mapped[Decimal] = mapped_column(Numeric(12, 2), default=Decimal("0.00"))
    active_trading_days: Mapped[int] = mapped_column(Integer, default=0)
    share_token: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    share_expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), nullable=False
    )

    trader: Mapped[Trader] = relationship(back_populates="statements")
