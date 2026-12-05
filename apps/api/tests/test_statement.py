from datetime import UTC, datetime, timedelta

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Statement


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

    # Download via expiring share link
    share_resp = await client.get(f"/api/statements/share/{data['share_token']}/pdf")
    assert share_resp.status_code == 200
    assert share_resp.content.startswith(b"%PDF")

    # Expire the token and confirm 410 Gone
    stmt = (
        await db_session.execute(select(Statement).where(Statement.id == data["statement_id"]))
    ).scalar_one()
    stmt.share_expires_at = datetime.now(UTC) - timedelta(hours=1)
    await db_session.commit()

    expired_resp = await client.get(f"/api/statements/share/{data['share_token']}/pdf")
    assert expired_resp.status_code == 410
