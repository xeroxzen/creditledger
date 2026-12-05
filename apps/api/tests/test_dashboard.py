from collections.abc import AsyncGenerator
from typing import Any

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from llm import get_llm_provider
from llm.base import LLMQuotaExhaustedError
from llm.mock import MockProvider
from main import app
from routes.dashboard import _insights_cache


class CountingProvider(MockProvider):
    """Counts insight generations, and can be told to fail like an exhausted quota."""

    def __init__(self) -> None:
        self.insight_calls = 0
        self.fail = False

    async def complete(
        self, messages: list[dict[str, str]], json_schema: dict[str, Any] | None = None
    ) -> dict[str, Any]:
        if "<ledger_summary>" in "".join(m["content"] for m in messages):
            self.insight_calls += 1
            if self.fail:
                raise LLMQuotaExhaustedError("quota spent")
        return await super().complete(messages, json_schema)


@pytest.fixture
async def counting(
    db_session: AsyncSession,
) -> AsyncGenerator[tuple[AsyncClient, CountingProvider]]:
    provider = CountingProvider()

    async def _override_db() -> AsyncGenerator[AsyncSession]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_llm_provider] = lambda: provider
    _insights_cache.clear()
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac, provider
    app.dependency_overrides.clear()
    _insights_cache.clear()


async def _record(client: AsyncClient, text: str) -> str:
    resp = await client.post("/channels/webchat", json={"phone": "+263771000077", "text": text})
    return resp.json()["trader_id"]


async def test_insights_are_generated_once_until_the_ledger_changes(
    counting: tuple[AsyncClient, CountingProvider],
) -> None:
    client, provider = counting
    trader_id = await _record(client, "sold tomatoes $20")

    first = (await client.get(f"/api/traders/{trader_id}/summary")).json()
    for _ in range(4):
        again = (await client.get(f"/api/traders/{trader_id}/summary")).json()
        assert again["insights"] == first["insights"]
    assert len(first["insights"]) == 3
    assert provider.insight_calls == 1

    await _record(client, "sold onions $5")
    changed = (await client.get(f"/api/traders/{trader_id}/summary")).json()
    assert provider.insight_calls == 2
    assert changed["insights"] != first["insights"]


async def test_summary_survives_a_model_failure(
    counting: tuple[AsyncClient, CountingProvider],
) -> None:
    client, provider = counting
    trader_id = await _record(client, "sold tomatoes $20")

    provider.fail = True
    resp = await client.get(f"/api/traders/{trader_id}/summary")
    assert resp.status_code == 200
    body = resp.json()
    assert body["total_income_usd"] == 20.0
    assert body["insights"] == []

    # Once insights exist, a later failure keeps showing the last good ones.
    provider.fail = False
    good = (await client.get(f"/api/traders/{trader_id}/summary")).json()["insights"]
    assert len(good) == 3
    await _record(client, "sold onions $5")
    provider.fail = True
    stale = await client.get(f"/api/traders/{trader_id}/summary")
    assert stale.status_code == 200
    assert stale.json()["insights"] == good
