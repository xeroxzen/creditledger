from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from models import Statement, Trader, Transaction

FOOTER_TEXT = "Self-reported by trader, AI-structured."


def _draw_footer(canvas, doc) -> None:  # type: ignore[no-untyped-def]
    canvas.saveState()
    canvas.setFont("Helvetica-Oblique", 8.5)
    canvas.setFillColor(colors.HexColor("#475569"))
    canvas.drawString(18 * mm, 12 * mm, FOOTER_TEXT)
    canvas.drawRightString(A4[0] - 18 * mm, 12 * mm, f"Bhuku Ledger • Page {doc.page}")
    canvas.restoreState()


def generate_statement_pdf(
    trader: Trader,
    statement: Statement,
    transactions: list[Transaction],
) -> bytes:
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        leftMargin=18 * mm,
        rightMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=22 * mm,
        title=f"Bhuku Monthly Statement - {trader.name}",
    )

    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "BhukuTitle",
        parent=styles["Heading1"],
        fontSize=18,
        textColor=colors.HexColor("#0f172a"),
        spaceAfter=4,
    )
    sub_style = ParagraphStyle(
        "BhukuSub",
        parent=styles["Normal"],
        fontSize=9.5,
        textColor=colors.HexColor("#475569"),
        spaceAfter=12,
    )
    section_style = ParagraphStyle(
        "BhukuSection",
        parent=styles["Heading2"],
        fontSize=12,
        textColor=colors.HexColor("#065f46"),
        spaceBefore=10,
        spaceAfter=6,
    )

    period_str = (
        f"{statement.period_start.strftime('%d %b %Y')} – "
        f"{statement.period_end.strftime('%d %b %Y')}"
    )
    total_days = max((statement.period_end - statement.period_start).days, 1)
    consistency_pct = min(round((statement.active_trading_days / total_days) * 100), 100)

    elements = [
        Paragraph("BHUKU — Monthly Trading Statement", title_style),
        Paragraph(
            f"<b>Trader:</b> {trader.name} &nbsp;|&nbsp; "
            f"<b>Business:</b> {trader.business_type.replace('_', ' ').title()} &nbsp;|&nbsp; "
            f"<b>Period:</b> {period_str}",
            sub_style,
        ),
        Paragraph("Cashflow & Consistency Summary", section_style),
    ]

    summary_data = [
        ["Metric", "USD", "ZiG"],
        [
            "Total Income (Sales & Loan In)",
            f"${float(statement.total_income_usd):,.2f}",
            f"ZiG {float(statement.total_income_zig):,.2f}",
        ],
        [
            "Total Outflows (Stock, Expenses, Loan Out)",
            f"${float(statement.total_expenses_usd):,.2f}",
            f"ZiG {float(statement.total_expenses_zig):,.2f}",
        ],
        [
            "Net Cashflow",
            f"${float(statement.net_usd):,.2f}",
            f"ZiG {float(statement.net_zig):,.2f}",
        ],
        [
            "Trading Consistency",
            f"{statement.active_trading_days} / {total_days} active days ({consistency_pct}%)",
            f"{len(transactions)} entries",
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

    tx_rows = [["Date", "Type", "Item", "Qty", "Amount", "Counterparty"]]
    for tx in transactions[:200]:
        amt_str = (
            f"${float(tx.amount):,.2f}" if tx.currency == "USD" else f"ZiG {float(tx.amount):,.2f}"
        )
        tx_rows.append(
            [
                tx.occurred_at.strftime("%Y-%m-%d"),
                tx.tx_type.replace("_", " "),
                tx.item[:28],
                f"{tx.quantity:g}" if tx.quantity is not None else "-",
                amt_str,
                (tx.counterparty or "-")[:18],
            ]
        )
    if len(tx_rows) == 1:
        tx_rows.append(["-", "-", "No transactions recorded in this period", "-", "-", "-"])

    tx_table = Table(tx_rows, colWidths=[24 * mm, 22 * mm, 52 * mm, 14 * mm, 28 * mm, 34 * mm])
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
