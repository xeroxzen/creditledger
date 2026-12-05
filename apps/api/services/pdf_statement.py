from collections.abc import Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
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

PRODUCT_NAME = "Creditledger"
FOOTER_TEXT = "Self-reported by trader, AI-structured."

_ZERO = Decimal("0.00")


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


def summarise_transactions(transactions: Sequence[Transaction]) -> StatementSummary:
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
        active_trading_days=len({tx.occurred_at.date() for tx in transactions}),
        entry_count=len(transactions),
    )


def _money(amount: Decimal | float, currency: str) -> str:
    value = float(amount)
    sign = "-" if value < 0 else ""
    prefix = "$" if currency == "USD" else "ZiG "
    return f"{sign}{prefix}{abs(value):,.2f}"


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
    """Render a statement PDF.

    Every figure in the summary is computed from ``transactions``, the same rows
    printed in the log, so a single PDF can never disagree with itself. The
    totals stored on ``statement`` are a snapshot from creation time and are not
    used here; only its period is.
    """
    generated_at = generated_at or datetime.now(UTC)
    summary = summarise_transactions(transactions)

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

    period_str = (
        f"{statement.period_start.strftime('%d %b %Y')} to "
        f"{statement.period_end.strftime('%d %b %Y')}"
    )
    total_days = max((statement.period_end - statement.period_start).days, 1)
    consistency_pct = min(round((summary.active_trading_days / total_days) * 100), 100)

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
    summary_table = Table(summary_data, colWidths=[85 * mm, 45 * mm, 44 * mm])
    summary_table.setStyle(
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
    elements.append(summary_table)
    elements.append(Spacer(1, 8))

    elements.append(Paragraph("Transaction Log", section_style))

    # Cells are plain strings, which reportlab draws literally (no markup
    # parsing), so item and counterparty text needs no escaping here.
    tx_rows = [["Date", "Type", "Item", "Qty", "Amount", "Counterparty"]]
    for tx in transactions:
        tx_rows.append(
            [
                tx.occurred_at.strftime("%Y-%m-%d"),
                tx.tx_type.replace("_", " "),
                tx.item[:28],
                f"{tx.quantity:g}" if tx.quantity is not None else "-",
                _money(tx.amount, tx.currency),
                (tx.counterparty or "-")[:18],
            ]
        )
    if len(tx_rows) == 1:
        tx_rows.append(["-", "-", "No transactions recorded in this period", "-", "-", "-"])

    # Every row is rendered; the table splits across pages and repeats its header.
    tx_table = Table(
        tx_rows,
        colWidths=[24 * mm, 22 * mm, 52 * mm, 14 * mm, 28 * mm, 34 * mm],
        repeatRows=1,
    )
    tx_table.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 8),
                ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#cbd5e1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f8fafc")]),
                ("PADDING", (0, 0), (-1, -1), 4.5),
            ]
        )
    )
    elements.append(tx_table)
    elements.append(Spacer(1, 10))
    elements.append(
        Paragraph(
            f"<i>Disclaimer: {FOOTER_TEXT} Shared only by explicit trader consent.</i>",
            sub_style,
        )
    )

    doc.build(elements, onFirstPage=_draw_footer, onLaterPages=_draw_footer)
    return buf.getvalue()
