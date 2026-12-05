from collections.abc import Iterator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from io import BytesIO

import pytest
from httpx import AsyncClient
from pypdf import PdfReader
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from config import get_settings
from models import Statement, Trader, Transaction
from services.links import share_url
from services.pdf_statement import (
    FOOTER_TEXT,
    generate_statement_pdf,
    summarise_transactions,
)

PERIOD_END = datetime(2026, 11, 30, 12, 0, tzinfo=UTC)
PERIOD_START = PERIOD_END - timedelta(days=30)


def _pages(pdf: bytes) -> list[str]:
    return [" ".join((page.extract_text() or "").split()) for page in PdfReader(BytesIO(pdf)).pages]


def _text(pdf: bytes) -> str:
    return " ".join(_pages(pdf))


def _trader(name: str = "Mai Chipo") -> Trader:
    return Trader(id="t-1", phone_hash="x" * 64, name=name, business_type="market_vendor")


def _statement(**totals: Decimal) -> Statement:
    return Statement(
        id="s-1",
        trader_id="t-1",
        period_start=PERIOD_START,
        period_end=PERIOD_END,
        active_trading_days=0,
        share_token="tok",
        share_expires_at=PERIOD_END + timedelta(hours=72),
        **totals,
    )


def _tx(
    tx_type: str,
    item: str,
    amount: str,
    currency: str = "USD",
    day: int = 0,
    counterparty: str | None = None,
    quantity: float | None = None,
) -> Transaction:
    return Transaction(
        trader_id="t-1",
        tx_type=tx_type,
        item=item,
        amount=Decimal(amount),
        currency=currency,
        counterparty=counterparty,
        quantity=quantity,
        occurred_at=PERIOD_START + timedelta(days=day, hours=1),
    )


def _sample_transactions() -> list[Transaction]:
    return [
        _tx("sale", "tomatoes", "1250.50", day=1, quantity=12),
        _tx("loan_in", "stokvel payout", "100.00", day=2, counterparty="Mukando"),
        _tx("purchase", "onions", "300.25", day=2, counterparty="Mbare Musika"),
        _tx("expense", "kombi fare", "50.00", day=3),
        _tx("sale", "cabbages", "8000.00", currency="ZiG", day=3),
        _tx("expense", "council levy", "9500.75", currency="ZiG", day=5),
    ]


@pytest.fixture
def fresh_settings(monkeypatch: pytest.MonkeyPatch) -> Iterator[pytest.MonkeyPatch]:
    """Lets a test set env vars and have get_settings() pick them up."""
    get_settings.cache_clear()
    yield monkeypatch
    monkeypatch.undo()
    get_settings.cache_clear()


def test_summary_is_computed_from_the_transactions() -> None:
    summary = summarise_transactions(_sample_transactions())
    assert summary.income_usd == Decimal("1350.50")
    assert summary.outflow_usd == Decimal("350.25")
    assert summary.net_usd == Decimal("1000.25")
    assert summary.income_zig == Decimal("8000.00")
    assert summary.outflow_zig == Decimal("9500.75")
    assert summary.net_zig == Decimal("-1500.75")
    assert summary.active_trading_days == 4
    assert summary.entry_count == 6


def test_pdf_header_summary_and_log_content() -> None:
    pdf = generate_statement_pdf(
        _trader(),
        _statement(),
        _sample_transactions(),
        generated_at=datetime(2026, 12, 5, 9, 0, tzinfo=UTC),
    )
    assert pdf.startswith(b"%PDF")

    reader = PdfReader(BytesIO(pdf))
    assert reader.metadata is not None
    assert reader.metadata.title == "Creditledger Monthly Statement - Mai Chipo"

    text = _text(pdf)
    assert "Bhuku" not in text

    # Header
    assert "Creditledger Monthly Trading Statement" in text
    assert "Trader: Mai Chipo" in text
    assert "Business: Market Vendor" in text
    assert "Period: 31 Oct 2026 to 30 Nov 2026" in text
    assert "Generated on 05 Dec 2026" in text

    # USD and ZiG income, outflows and net
    assert "Total Income (Sales & Loan In) $1,350.50 ZiG 8,000.00" in text
    assert "Total Outflows (Stock, Expenses, Loan Out) $350.25 ZiG 9,500.75" in text
    assert "Net Cashflow $1,000.25 -ZiG 1,500.75" in text

    # Trading consistency
    assert "Trading Consistency 4 / 30 active days (13%) 6 entries" in text

    # Top items: sales only (a loan is not an item sold), outflows separately
    assert (
        "Top Selling Items Item Entries Sales tomatoes 1 $1,250.50 cabbages 1 ZiG 8,000.00" in text
    )
    assert "stokvel payout 1" not in text
    assert "Top Outflows Item Entries Spent" in text
    assert "council levy 1 ZiG 9,500.75" in text
    assert "onions 1 $300.25" in text

    # Most recent entries, newest first
    assert "Most Recent Entries (6 of 6)" in text
    assert (
        "Date Type Item Amount Counterparty 2026-11-05 expense council levy ZiG 9,500.75 -" in text
    )
    assert "2026-11-02 loan in stokvel payout $100.00 Mukando" in text
    assert "2026-11-01 sale tomatoes $1,250.50 -" in text

    assert FOOTER_TEXT == "Self-reported by trader, AI-structured."
    assert FOOTER_TEXT in text


def test_pdf_with_no_transactions() -> None:
    text = _text(generate_statement_pdf(_trader(), _statement(), []))
    assert "No transactions recorded in this period" in text
    assert "Net Cashflow $0.00 ZiG 0.00" in text
    assert "0 / 30 active days (0%) 0 entries" in text
    assert FOOTER_TEXT in text


def test_many_transactions_still_fit_on_one_page() -> None:
    txs = [_tx("sale", f"item-{i % 7}", "1.00", day=i % 30) for i in range(260)]
    txs.append(_tx("expense", "rent", "40.00", day=29))
    pdf = generate_statement_pdf(_trader("A" * 120), _statement(), txs)

    pages = _pages(pdf)
    assert len(pages) == 1
    text = pages[0]
    assert FOOTER_TEXT in text
    assert "Creditledger | Page 1" in text
    assert "261 entries" in text
    assert "Total Income (Sales & Loan In) $260.00" in text
    assert "Most Recent Entries (8 of 261)" in text
    # item-0..item-5 were each sold 38 times and item-6 37 times: the top five show.
    assert "item-0 38 $38.00" in text
    assert "item-6" not in text.split("Top Outflows")[0]
    assert "rent 1 $40.00" in text


def test_top_items_group_by_item_and_currency() -> None:
    from services.pdf_statement import top_items

    txs = [
        _tx("sale", "Tomatoes", "5.00"),
        _tx("sale", "tomatoes ", "7.00"),
        _tx("sale", "tomatoes", "100.00", currency="ZiG"),
        _tx("sale", "bread", "50.00"),
        _tx("expense", "kombi", "2.00"),
    ]
    assert top_items(txs, {"sale"}) == [
        ("Tomatoes", "USD", 2, Decimal("12.00")),
        ("bread", "USD", 1, Decimal("50.00")),
        ("tomatoes", "ZiG", 1, Decimal("100.00")),
    ]
    assert top_items(txs, {"sale"}, limit=1) == [("Tomatoes", "USD", 2, Decimal("12.00"))]


def test_markup_characters_in_names_are_rendered_literally() -> None:
    name = "Mai Chipo & Sons <b>"
    txs = [
        _tx("sale", "<i>rice & beans</i>", "5.00", counterparty="<para>Tete & Co"),
        _tx("expense", "a < b > c", "1.00", day=1, counterparty="</b>"),
    ]
    pdf = generate_statement_pdf(_trader(name), _statement(), txs)

    text = _text(pdf)
    assert f"Trader: {name}" in text
    assert "&amp;" not in text
    assert "<i>rice & beans</i>" in text
    assert "<para>Tete & Co" in text
    assert "a < b > c" in text
    assert FOOTER_TEXT in text


def test_pdf_ignores_stale_totals_stored_on_the_statement() -> None:
    # Totals frozen at creation time (as if an entry was later removed).
    stale = _statement(
        total_income_usd=Decimal("999.00"),
        total_expenses_usd=Decimal("111.00"),
        net_usd=Decimal("888.00"),
    )
    stale.active_trading_days = 25
    text = _text(generate_statement_pdf(_trader(), stale, [_tx("sale", "maize", "40.00")]))

    assert "Total Income (Sales & Loan In) $40.00" in text
    assert "Net Cashflow $40.00" in text
    assert "1 / 30 active days (3%) 1 entries" in text
    assert "999.00" not in text
    assert "888.00" not in text


def test_share_url_is_absolute(fresh_settings: pytest.MonkeyPatch) -> None:
    assert share_url("abc") == "http://localhost:8000/api/statements/share/abc/pdf"

    fresh_settings.setenv("PUBLIC_BASE_URL", "https://example.test/")
    get_settings.cache_clear()
    assert share_url("abc-_1") == "https://example.test/api/statements/share/abc-_1/pdf"
    assert share_url("abc", base_url="https://other.test") == (
        "https://other.test/api/statements/share/abc/pdf"
    )


@pytest.mark.asyncio
async def test_statement_pdf_and_expiring_share_link(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    await client.post(
        "/channels/webchat",
        json={"phone": demo_phone, "text": "sold tomatoes $20 and paid kombi $2"},
    )

    r_stmt = await client.post(
        "/channels/webchat",
        json={"phone": demo_phone, "text": "statement"},
    )
    assert r_stmt.status_code == 200
    data = r_stmt.json()
    assert data["statement_id"] is not None
    assert data["share_token"] is not None

    # Download direct PDF
    pdf_resp = await client.get(f"/api/statements/{data['statement_id']}/pdf")
    assert pdf_resp.status_code == 200
    assert pdf_resp.headers["content-type"] == "application/pdf"
    assert pdf_resp.content.startswith(b"%PDF")
    disposition = pdf_resp.headers["content-disposition"]
    assert disposition.startswith('attachment; filename="creditledger-statement-')

    # Download via expiring share link
    share_resp = await client.get(f"/api/statements/share/{data['share_token']}/pdf")
    assert share_resp.status_code == 200
    assert share_resp.content.startswith(b"%PDF")
    assert share_resp.headers["content-disposition"].startswith(
        'inline; filename="creditledger-shared-statement-'
    )
    shared_text = _text(share_resp.content)
    assert "Creditledger Monthly Trading Statement" in shared_text
    assert "Total Income (Sales & Loan In) $20.00" in shared_text
    assert "Total Outflows (Stock, Expenses, Loan Out) $2.00" in shared_text
    assert "Net Cashflow $18.00" in shared_text
    assert FOOTER_TEXT in shared_text

    # Expire the token and confirm 410 Gone
    stmt = (
        await db_session.execute(select(Statement).where(Statement.id == data["statement_id"]))
    ).scalar_one()
    stmt.share_expires_at = datetime.now(UTC) - timedelta(hours=1)
    await db_session.commit()

    expired_resp = await client.get(f"/api/statements/share/{data['share_token']}/pdf")
    assert expired_resp.status_code == 410


@pytest.mark.asyncio
async def test_unknown_share_token_is_404(client: AsyncClient) -> None:
    resp = await client.get("/api/statements/share/not-a-real-token/pdf")
    assert resp.status_code == 404

    resp = await client.get("/api/statements/not-a-real-id/pdf")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_share_token_ttl_comes_from_settings(
    client: AsyncClient,
    db_session: AsyncSession,
    demo_phone: str,
    fresh_settings: pytest.MonkeyPatch,
) -> None:
    fresh_settings.setenv("SHARE_TOKEN_TTL_HOURS", "5")
    get_settings.cache_clear()
    assert get_settings().share_token_ttl_hours == 5

    await client.post("/channels/webchat", json={"phone": demo_phone, "text": "sold maize $10"})
    before = datetime.now(UTC)
    data = (
        await client.post("/channels/webchat", json={"phone": demo_phone, "text": "statement"})
    ).json()
    after = datetime.now(UTC)

    stmt = (
        await db_session.execute(select(Statement).where(Statement.id == data["statement_id"]))
    ).scalar_one()
    expires = stmt.share_expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=UTC)
    assert before + timedelta(hours=5) <= expires <= after + timedelta(hours=5)

    url = f"/api/statements/share/{data['share_token']}/pdf"

    # Just inside the TTL: still served.
    stmt.share_expires_at = datetime.now(UTC) + timedelta(seconds=30)
    await db_session.commit()
    assert (await client.get(url)).status_code == 200

    # Just past it: gone.
    stmt.share_expires_at = datetime.now(UTC) - timedelta(seconds=1)
    await db_session.commit()
    gone = await client.get(url)
    assert gone.status_code == 410
    assert not gone.content.startswith(b"%PDF")


@pytest.mark.asyncio
async def test_pdf_totals_follow_the_log_after_an_entry_is_deleted(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    await client.post(
        "/channels/webchat",
        json={"phone": demo_phone, "text": "sold tomatoes $20 and paid kombi $2"},
    )
    data = (
        await client.post("/channels/webchat", json={"phone": demo_phone, "text": "statement"})
    ).json()

    txs = list((await db_session.execute(select(Transaction))).scalars().all())
    expense = next(tx for tx in txs if tx.tx_type == "expense")
    assert (await client.delete(f"/api/transactions/{expense.id}")).status_code == 204

    # The stored snapshot still carries the old figures...
    stmt = (
        await db_session.execute(select(Statement).where(Statement.id == data["statement_id"]))
    ).scalar_one()
    assert stmt.total_expenses_usd == Decimal("2.00")

    # ...but the PDF's summary matches the rows it prints.
    resp = await client.get(f"/api/statements/share/{data['share_token']}/pdf")
    text = _text(resp.content)
    assert "kombi" not in text
    assert "Total Outflows (Stock, Expenses, Loan Out) $0.00" in text
    assert "Net Cashflow $20.00" in text
    assert "1 entries" in text
