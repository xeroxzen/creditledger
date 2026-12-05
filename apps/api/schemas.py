from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

TxType = Literal["sale", "purchase", "expense", "loan_in", "loan_out"]
Currency = Literal["USD", "ZiG"]
Language = Literal["en", "sn", "nd"]


class ExtractedTransaction(BaseModel):
    type: TxType
    item: str = Field(min_length=1, max_length=160)
    quantity: float | None = None
    amount: Decimal = Field(gt=0)
    currency: Currency = "USD"
    counterparty: str | None = None
    confidence: float = Field(ge=0.0, le=1.0)


class ExtractionResult(BaseModel):
    transactions: list[ExtractedTransaction] = Field(default_factory=list)
    clarifying_question: str | None = None
    language: Language = "en"


class WeeklyInsightsResult(BaseModel):
    insights: list[str] = Field(min_length=1, max_length=5)
    language: Language = "en"


class TraderOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    phone_hash: str
    name: str
    language: str
    business_type: str
    consent_opt_in: bool
    consent_lender_share: bool
    created_at: datetime


class TraderLookup(BaseModel):
    phone: str = Field(min_length=3, max_length=40)


class TransactionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    trader_id: str
    source_message_id: str | None
    tx_type: str
    item: str
    quantity: float | None
    amount: Decimal
    currency: str
    counterparty: str | None
    confidence: float
    is_edited: bool
    occurred_at: datetime


class TransactionUpdate(BaseModel):
    tx_type: TxType | None = None
    item: str | None = Field(default=None, min_length=1, max_length=160)
    quantity: float | None = None
    amount: Decimal | None = Field(default=None, gt=0)
    currency: Currency | None = None
    counterparty: str | None = None


class MessageOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    channel: str
    direction: str
    raw_text: str
    was_voice_note: bool
    language_detected: str
    created_at: datetime


class StatementOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    trader_id: str
    period_start: datetime
    period_end: datetime
    total_income_usd: Decimal
    total_expenses_usd: Decimal
    net_usd: Decimal
    total_income_zig: Decimal
    total_expenses_zig: Decimal
    net_zig: Decimal
    active_trading_days: int
    share_token: str
    share_expires_at: datetime
    created_at: datetime


class CurrencyTotalsOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    income: Decimal
    outflow: Decimal
    net: Decimal


class MonthSummaryOut(BaseModel):
    """One calendar month of a trader's ledger, in local time (Africa/Harare)."""

    model_config = ConfigDict(from_attributes=True)

    month: str  # "2026-11"
    label: str  # "November 2026"
    entry_count: int
    active_trading_days: int
    totals: dict[str, CurrencyTotalsOut]  # keys: "USD", "ZiG"


class DailyChartPoint(BaseModel):
    date: str
    income_usd: float
    expenses_usd: float
    net_usd: float


class DashboardSummary(BaseModel):
    trader: TraderOut
    total_income_usd: float
    total_expenses_usd: float
    net_usd: float
    total_income_zig: float
    total_expenses_zig: float
    net_zig: float
    transaction_count: int
    active_trading_days: int
    daily_series: list[DailyChartPoint]
    insights: list[str]
