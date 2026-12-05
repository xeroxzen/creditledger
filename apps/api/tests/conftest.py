from collections.abc import AsyncGenerator, Iterator
from contextlib import nullcontext

import pytest
import pytest_asyncio
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from channels.whatsapp_twilio import get_session_factory
from database import Base, get_db
from llm import get_llm_provider
from llm.mock import MockProvider
from main import app
from services.commands import pending_deletions
from services.safety import rate_limiter


@pytest_asyncio.fixture
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", echo=False)
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    session_factory = async_sessionmaker(engine, expire_on_commit=False, class_=AsyncSession)
    async with session_factory() as session:
        yield session

    await engine.dispose()


@pytest_asyncio.fixture
async def client(db_session: AsyncSession) -> AsyncGenerator[AsyncClient, None]:
    async def _override_db() -> AsyncGenerator[AsyncSession, None]:
        yield db_session

    app.dependency_overrides[get_db] = _override_db
    app.dependency_overrides[get_llm_provider] = lambda: MockProvider()

    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


@pytest.fixture(autouse=True)
def _reset_conversation_state() -> None:
    """Rate limits and pending deletes live in process memory; tests must not share them."""
    rate_limiter.clear()
    pending_deletions.clear()


@pytest.fixture
def demo_phone() -> str:
    return "+263771000099"


@pytest.fixture
def whatsapp_sessions(client: AsyncClient, db_session: AsyncSession) -> Iterator[None]:
    """The WhatsApp webhook opens its own sessions; point them at the test database."""
    app.dependency_overrides[get_session_factory] = lambda: lambda: nullcontext(db_session)
    yield
    app.dependency_overrides.pop(get_session_factory, None)
