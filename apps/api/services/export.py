"""Per-month figures and CSV downloads of a trader's ledger.

Days and months are read on the trader's local calendar (see services/timeutil.py). Money
stays Decimal throughout, and USD and ZiG are never added together.
"""

from __future__ import annotations

import csv
import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from decimal import Decimal
from io import StringIO

from models import Transaction
from services.ledger import INCOME_TYPES, OUTFLOW_TYPES
from services.timeutil import local_month_key, month_label, to_local

CURRENCIES = ("USD", "ZiG")

_ZERO = Decimal("0.00")
_CENT = Decimal("0.01")
# Excel and Google Sheets read a UTF-8 CSV correctly only when it starts with a byte order mark.
_BOM = "﻿"
# A cell that starts with one of these is run as a formula by spreadsheet programs.
_FORMULA_STARTS = ("=", "+", "-", "@", "\t", "\r")

LEDGER_COLUMNS = (
    "date",
    "time",
    "type",
    "item",
    "quantity",
    "counterparty",
    "currency",
    "money_in",
    "money_out",
    "confidence",
    "edited",
)
MONTH_COLUMNS = (
    "month",
    "entries",
    "active_days",
    "usd_in",
    "usd_out",
    "usd_net",
    "zig_in",
    "zig_out",
    "zig_net",
)


@dataclass(frozen=True)
class CurrencyTotals:
    income: Decimal
    outflow: Decimal

    @property
    def net(self) -> Decimal:
        return self.income - self.outflow


@dataclass(frozen=True)
class MonthFigures:
    month: str  # "2026-11"
    label: str  # "November 2026"
    entry_count: int
    active_trading_days: int
    totals: dict[str, CurrencyTotals]  # one entry per currency in CURRENCIES


def monthly_figures(transactions: Iterable[Transaction]) -> list[MonthFigures]:
    """One row per local calendar month that has entries, newest month first."""
    by_month: dict[str, list[Transaction]] = {}
    for tx in transactions:
        by_month.setdefault(local_month_key(tx.occurred_at), []).append(tx)

    rows: list[MonthFigures] = []
    for month in sorted(by_month, reverse=True):
        txs = by_month[month]
        totals = {
            currency: CurrencyTotals(
                income=sum(
                    (t.amount for t in txs if t.currency == currency and t.tx_type in INCOME_TYPES),
                    _ZERO,
                ),
                outflow=sum(
                    (
                        t.amount
                        for t in txs
                        if t.currency == currency and t.tx_type in OUTFLOW_TYPES
                    ),
                    _ZERO,
                ),
            )
            for currency in CURRENCIES
        }
        year, month_number = (int(part) for part in month.split("-"))
        rows.append(
            MonthFigures(
                month=month,
                label=month_label(year, month_number),
                entry_count=len(txs),
                active_trading_days=len({to_local(t.occurred_at).date() for t in txs}),
                totals=totals,
            )
        )
    return rows


def _amount(value: Decimal) -> str:
    """A plain decimal with two places: no currency symbol and no thousands separator."""
    return f"{value.quantize(_CENT)}"


def safe_cell(value: str | None) -> str:
    """Text from a trader's message, made safe to open in a spreadsheet.

    A leading =, +, -, @, tab or carriage return would make the cell a formula, so such a
    value gets a single quote in front, which spreadsheets show as plain text.
    """
    text = value or ""
    return f"'{text}" if text.startswith(_FORMULA_STARTS) else text


def _write_csv(header: Sequence[str], rows: Iterable[Sequence[str]]) -> str:
    buf = StringIO()
    writer = csv.writer(buf, lineterminator="\r\n")
    writer.writerow(header)
    writer.writerows(rows)
    return _BOM + buf.getvalue()


def ledger_csv(transactions: Iterable[Transaction]) -> str:
    """The ledger as CSV text, oldest entry first, with local date and time."""
    rows = []
    for tx in transactions:
        when = to_local(tx.occurred_at)
        amount = _amount(tx.amount)
        rows.append(
            (
                when.strftime("%Y-%m-%d"),
                when.strftime("%H:%M"),
                safe_cell(tx.tx_type),
                safe_cell(tx.item),
                f"{tx.quantity:g}" if tx.quantity is not None else "",
                safe_cell(tx.counterparty),
                safe_cell(tx.currency),
                amount if tx.tx_type in INCOME_TYPES else "",
                amount if tx.tx_type in OUTFLOW_TYPES else "",
                f"{tx.confidence:.2f}",
                "yes" if tx.is_edited else "no",
            )
        )
    return _write_csv(LEDGER_COLUMNS, rows)


def months_csv(months: Iterable[MonthFigures]) -> str:
    """The per-month balance sheet as CSV text, newest month first."""
    rows = []
    for row in months:
        usd, zig = row.totals["USD"], row.totals["ZiG"]
        rows.append(
            (
                row.month,
                str(row.entry_count),
                str(row.active_trading_days),
                _amount(usd.income),
                _amount(usd.outflow),
                _amount(usd.net),
                _amount(zig.income),
                _amount(zig.outflow),
                _amount(zig.net),
            )
        )
    return _write_csv(MONTH_COLUMNS, rows)


def filename_slug(name: str | None) -> str:
    """A trader name reduced to lowercase ASCII letters, digits and hyphens for a filename."""
    slug = re.sub(r"[^a-z0-9]+", "-", (name or "").lower()).strip("-")
    return slug[:40].strip("-") or "trader"
