from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from models import Statement, Trader, Transaction
from services.ledger import INCOME_TYPES, OUTFLOW_TYPES
from services.timeutil import calendar_month_of_period, days_in_month, to_local

PRODUCT_NAME = "Creditledger"
FOOTER_TEXT = "Self-reported by trader, AI-structured."

_ZERO = Decimal("0.00")
TOP_ROWS = 5
RECENT_ROWS = 8


@dataclass(frozen=True)
class StatementSummary:
    """Figures for one rendered statement, derived from the rows that are printed."""

    income_usd: Decimal
    outflow_usd: Decimal
    income_zig: Decimal
    outflow_zig: Decimal
    active_trading_days: int
    entry_count: int

    @property
    def net_usd(self) -> Decimal:
        return self.income_usd - self.outflow_usd

    @property
    def net_zig(self) -> Decimal:
        return self.income_zig - self.outflow_zig


def summarise_transactions(
    transactions: Sequence[Transaction], *, local_days: bool = False
) -> StatementSummary:
    """Totals for a set of entries. ``local_days`` counts active days on the trader's local
    calendar (Africa/Harare) instead of the UTC one."""

    def day(tx: Transaction) -> date:
        return to_local(tx.occurred_at).date() if local_days else tx.occurred_at.date()

    def total(currency: str, types: set[str]) -> Decimal:
        return sum(
            (tx.amount for tx in transactions if tx.currency == currency and tx.tx_type in types),
            _ZERO,
        )

    return StatementSummary(
        income_usd=total("USD", INCOME_TYPES),
        outflow_usd=total("USD", OUTFLOW_TYPES),
        income_zig=total("ZiG", INCOME_TYPES),
        outflow_zig=total("ZiG", OUTFLOW_TYPES),
        active_trading_days=len({day(tx) for tx in transactions}),
        entry_count=len(transactions),
    )


def _money(amount: Decimal | float, currency: str) -> str:
    value = float(amount)
    sign = "-" if value < 0 else ""
    prefix = "$" if currency == "USD" else "ZiG "
    return f"{sign}{prefix}{abs(value):,.2f}"


def top_items(
    transactions: Sequence[Transaction], types: set[str], limit: int = TOP_ROWS
) -> list[tuple[str, str, int, Decimal]]:
    """(item, currency, entries, total) for the most frequent items of ``types``.

    Items are grouped per currency because USD and ZiG are never added together. Ties
    on entry count go USD first, then to the larger total: a ZiG total is not compared
    with a USD one.
    """
    assert limit > 0
    groups: dict[tuple[str, str], tuple[str, int, Decimal]] = {}
    for tx in transactions:
        if tx.tx_type not in types:
            continue
        key = (tx.item.strip().lower(), tx.currency)
        name, count, total = groups.get(key, (tx.item.strip(), 0, _ZERO))
        groups[key] = (name, count + 1, total + tx.amount)
    ranked = sorted(groups.items(), key=lambda kv: (-kv[1][1], kv[0][1] != "USD", -kv[1][2], kv[0]))
    return [(name, cur, count, total) for (_, cur), (name, count, total) in ranked[:limit]]


def _table_style(header_color: str) -> TableStyle:
    return TableStyle(
        [
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor(header_color)),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 8.5),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]
    )


def _ranked_table(rows: list[tuple[str, str, int, Decimal]], amount_label: str) -> Table:
    # Cells are plain strings, which reportlab draws literally (no markup parsing).
    data = [["Item", "Entries", amount_label]]
    data += [[name[:40], str(count), _money(total, cur)] for name, cur, count, total in rows]
    if not rows:
        data.append(["None recorded in this period", "-", "-"])
    table = Table(data, colWidths=[104 * mm, 30 * mm, 40 * mm])
    table.setStyle(_table_style("#065f46"))
    return table


def _recent_table(recent: Sequence[Transaction], *, local_dates: bool = False) -> Table:
    data = [["Date", "Type", "Item", "Amount", "Counterparty"]]
    for tx in recent:
        data.append(
            [
                (to_local(tx.occurred_at) if local_dates else tx.occurred_at).strftime("%Y-%m-%d"),
                tx.tx_type.replace("_", " "),
                tx.item[:34],
                _money(tx.amount, tx.currency),
                (tx.counterparty or "-")[:22],
            ]
        )
    if not recent:
        data.append(["-", "-", "No transactions recorded in this period", "-", "-"])
    table = Table(data, colWidths=[24 * mm, 22 * mm, 60 * mm, 30 * mm, 38 * mm])
    table.setStyle(_table_style("#1e293b"))
    return table


def _summary_table(summary: StatementSummary, total_days: int) -> Table:
    consistency_pct = min(round((summary.active_trading_days / total_days) * 100), 100)
    summary_data = [
        ["Metric", "USD", "ZiG"],
        [
            "Total Income (Sales & Loan In)",
            _money(summary.income_usd, "USD"),
            _money(summary.income_zig, "ZiG"),
        ],
        [
            "Total Outflows (Stock, Expenses, Loan Out)",
            _money(summary.outflow_usd, "USD"),
            _money(summary.outflow_zig, "ZiG"),
        ],
        [
            "Net Cashflow",
            _money(summary.net_usd, "USD"),
            _money(summary.net_zig, "ZiG"),
        ],
        [
            "Trading Consistency",
            f"{summary.active_trading_days} / {total_days} active days ({consistency_pct}%)",
            f"{summary.entry_count} entries",
        ],
    ]
    table = Table(summary_data, colWidths=[85 * mm, 45 * mm, 44 * mm])
    table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#065f46")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("FONTNAME", (0, 3), (-1, 3), "Helvetica-Bold"),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    return table


def _paragraph_styles() -> tuple[ParagraphStyle, ParagraphStyle, ParagraphStyle]:
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "StatementTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "StatementSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "StatementSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#065f46"),
        spaceBefore=10,
        spaceAfter=6,
    )
    return title_style, sub_style, section_style


def _draw_footer(canvas, doc) -> None:  # type: ignore[no-untyped-def]
    canvas.saveState()
    canvas.setFont("Helvetica-Oblique", 8.5)
    canvas.setFillColor(colors.HexColor("#475569"))
    canvas.drawString(18 * mm, 12 * mm, FOOTER_TEXT)
    canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"{PRODUCT_NAME} | Page {doc.page}")
    canvas.restoreState()


def generate_statement_pdf(
    trader: Trader,
    statement: Statement,
    transactions: Sequence[Transaction],
    generated_at: datetime | None = None,
) -> bytes:
    """Render a one-page statement PDF: summary, top items, top outflows and the most
    recent entries. However many transactions there are, the layout stays one page.

    Every figure in the summary is computed from ``transactions``, the same rows the
    tables are built from, so a single PDF can never disagree with itself. The
    totals stored on ``statement`` are a snapshot from creation time and are not
    used here; only its period is.
    """
    generated_at = generated_at or datetime.now(UTC)
    # A statement made for a chosen calendar month is read on the trader's local calendar:
    # its period, its dates and its day count. A rolling statement keeps its UTC dates.
    calendar_month = calendar_month_of_period(statement.period_start, statement.period_end)
    summary = summarise_transactions(transactions, local_days=calendar_month is not None)

    def shown(moment: datetime) -> datetime:
        return to_local(moment) if calendar_month else moment

    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title=f"{PRODUCT_NAME} Monthly Statement - {trader.name}",
        author=PRODUCT_NAME,
    )

    title_style, sub_style, section_style = _paragraph_styles()

    period_str = (
        f"{shown(statement.period_start).strftime('%d %b %Y')} to "
        f"{shown(statement.period_end).strftime('%d %b %Y')}"
    )
    if calendar_month:
        total_days = days_in_month(*calendar_month)
    else:
        total_days = max((statement.period_end - statement.period_start).days, 1)

    # trader.name comes from the WhatsApp profile name, so it is user-controlled
    # and must be escaped before it goes into Paragraph markup.
    trader_name = escape(trader.name or "Trader")
    business = escape((trader.business_type or "").replace("_", " ").title())

    elements = [
        Paragraph(f"{PRODUCT_NAME} Monthly Trading Statement", title_style),
        Paragraph(
            f"<b>Trader:</b> {trader_name} &nbsp;|&nbsp; "
            f"<b>Business:</b> {business} &nbsp;|&nbsp; "
            f"<b>Period:</b> {period_str}<br/>"
            f"Generated on {generated_at.strftime('%d %b %Y')}. Figures reflect the "
            f"trader's ledger as it stood on that date.",
            sub_style,
        ),
        Paragraph("Cashflow &amp; Consistency Summary", section_style),
    ]

    elements.append(_summary_table(summary, total_days))
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("Top Selling Items", section_style))
    elements.append(_ranked_table(top_items(transactions, {"sale"}), "Sales"))
    elements.append(Paragraph("Top Outflows", section_style))
    elements.append(_ranked_table(top_items(transactions, OUTFLOW_TYPES), "Spent"))

    recent = sorted(transactions, key=lambda tx: tx.occurred_at, reverse=True)[:RECENT_ROWS]
    elements.append(
        Paragraph(f"Most Recent Entries ({len(recent)} of {summary.entry_count})", section_style)
    )
    elements.append(_recent_table(recent, local_dates=calendar_month is not None))
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            f"<i>Disclaimer: {FOOTER_TEXT} Shared only by explicit trader consent.</i>",
            sub_style,
        )
    )

    doc.build(elements, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()
