"""The conversation flows every channel shares, driven through the WebChat endpoint."""

import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from llm import get_llm_provider
from llm.base import LLMQuotaExhaustedError
from llm.mock import MockProvider
from main import app
from models import Message, Trader, Transaction
from services.commands import (
    PendingConfirmations,
    is_confirmation,
    is_decline,
    parse_language_command,
)
from services.safety import RateLimiter


async def _send(client: AsyncClient, phone: str, text: str, consent: bool = True) -> dict:
    resp = await client.post(
        "/channels/webchat", json={"phone": phone, "text": text, "consent_accepted": consent}
    )
    assert resp.status_code == 200
    return resp.json()


class SpyProvider(MockProvider):
    """Records every text that reaches the model."""

    def __init__(self) -> None:
        super().__init__()
        self.seen: list[str] = []

    async def moderate(self, text: str):  # type: ignore[no-untyped-def]
        self.seen.append(text)
        return await super().moderate(text)

    async def extract(self, text: str):  # type: ignore[no-untyped-def]
        self.seen.append(text)
        return await super().extract(text)


@pytest.fixture
def spy(client: AsyncClient) -> SpyProvider:
    provider = SpyProvider()
    app.dependency_overrides[get_llm_provider] = lambda: provider
    return provider


# --- consent -------------------------------------------------------------------------


async def test_first_message_asks_for_consent_and_records_nothing(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    first = await _send(client, demo_phone, "sold tomatoes $12", consent=False)
    assert "Reply 'YES'" in first["reply"]
    assert first["recorded_transaction_ids"] == []
    assert (await db_session.execute(select(Transaction))).scalars().all() == []

    assert "opted in" in (await _send(client, demo_phone, "yes", consent=False))["reply"]
    recorded = await _send(client, demo_phone, "sold tomatoes $12", consent=False)
    assert len(recorded["recorded_transaction_ids"]) == 1


async def test_consent_prompt_follows_the_first_message_language(
    client: AsyncClient, demo_phone: str
) -> None:
    reply = (await _send(client, demo_phone, "ndatengesa madomasi $12", consent=False))["reply"]
    assert reply.startswith("Mauya kuCreditledger")


# --- language --------------------------------------------------------------------------


async def test_language_is_detected_from_the_message(client: AsyncClient, demo_phone: str) -> None:
    assert (await _send(client, demo_phone, "ngithengise itamatisi $12"))["reply"]
    assert (await _send(client, demo_phone, "usizo"))["reply"].startswith("Creditledger Usizo")


@pytest.mark.parametrize(
    ("command", "expected_start", "help_start"),
    [
        ("language sn", "Mutauro wachinjwa", "Creditledger Rubatsiro"),
        ("Language ND", "Ulimi seluguqulelwe", "Creditledger Usizo"),
        ("language english", "Language set to English", "Creditledger Help"),
        ("mutauro shona", "Mutauro wachinjwa", "Creditledger Rubatsiro"),
    ],
)
async def test_language_command_changes_reply_language(
    client: AsyncClient,
    db_session: AsyncSession,
    demo_phone: str,
    command: str,
    expected_start: str,
    help_start: str,
) -> None:
    await _send(client, demo_phone, "sold tomatoes $12")
    assert (await _send(client, demo_phone, command))["reply"].startswith(expected_start)
    # "?" carries no language of its own, so the chosen one is used.
    assert (await _send(client, demo_phone, "?"))["reply"].startswith(help_start)


async def test_language_command_without_a_known_code_shows_usage(
    client: AsyncClient, demo_phone: str
) -> None:
    await _send(client, demo_phone, "sold tomatoes $12")
    for text in ("language", "language fr"):
        assert "'language sn'" in (await _send(client, demo_phone, text))["reply"]


async def test_language_command_before_consent_shows_consent_in_that_language(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    reply = (await _send(client, demo_phone, "language nd", consent=False))["reply"]
    assert reply.startswith("Siyakwamukela kuCreditledger")
    trader = (await db_session.execute(select(Trader))).scalar_one()
    assert trader.language == "nd"
    assert trader.consent_opt_in is False


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("language sn", "sn"),
        ("lang nd", "nd"),
        ("Language: English", None),
        ("language en!", "en"),
        ("ulimi isindebele", "nd"),
        ("language", ""),
        ("language klingon", ""),
        ("language is hard to learn", None),
        ("sold tomatoes $12", None),
    ],
)
def test_parse_language_command(text: str, expected: str | None) -> None:
    assert parse_language_command(text) == expected


# --- delete my data ----------------------------------------------------------------------


async def test_delete_needs_yes_and_then_removes_everything(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    await _send(client, demo_phone, "sold tomatoes $12")
    prompt = await _send(client, demo_phone, "delete my data")
    assert "Reply 'YES' within 5 minutes" in prompt["reply"]
    assert len((await db_session.execute(select(Transaction))).scalars().all()) == 1

    done = await _send(client, demo_phone, "YES")
    assert "permanently deleted" in done["reply"]
    for model in (Trader, Message, Transaction):
        assert (await db_session.execute(select(model))).scalars().all() == []


async def test_delete_is_cancelled_by_no(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    await _send(client, demo_phone, "sold tomatoes $12")
    await _send(client, demo_phone, "delete my data")
    assert "cancelled" in (await _send(client, demo_phone, "no"))["reply"]

    # The yes window is gone: a late YES does not delete.
    await _send(client, demo_phone, "yes")
    assert len((await db_session.execute(select(Transaction))).scalars().all()) == 1


async def test_any_other_message_cancels_delete_and_is_processed(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    await _send(client, demo_phone, "delete my data")
    recorded = await _send(client, demo_phone, "sold onions $5")
    assert len(recorded["recorded_transaction_ids"]) == 1

    await _send(client, demo_phone, "yes")
    assert len((await db_session.execute(select(Transaction))).scalars().all()) == 1


async def test_delete_confirmation_is_per_phone(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    other = "+263771999888"
    await _send(client, demo_phone, "sold tomatoes $12")
    await _send(client, other, "sold onions $5")
    await _send(client, demo_phone, "delete my data")

    await _send(client, other, "yes")
    assert len((await db_session.execute(select(Trader))).scalars().all()) == 2


def test_pending_confirmation_expires() -> None:
    pending = PendingConfirmations(ttl_seconds=300)
    pending.add("a", now=0)
    pending.add("b", now=0)
    assert pending.pop("a", now=299) is True
    assert pending.pop("a", now=299) is False
    assert pending.pop("b", now=301) is False


def test_pending_confirmation_is_bounded() -> None:
    pending = PendingConfirmations(ttl_seconds=300, max_keys=2)
    for i, key in enumerate("abc"):
        pending.add(key, now=i)
    assert pending.pop("a", now=3) is False
    assert pending.pop("c", now=3) is True


@pytest.mark.parametrize("text", ["YES", "ehe", "Yebo!", " yes. "])
def test_confirmation_words(text: str) -> None:
    assert is_confirmation(text)


@pytest.mark.parametrize("text", ["ok", "start", "yes please delete", "sold tomatoes"])
def test_not_a_confirmation(text: str) -> None:
    assert not is_confirmation(text)


@pytest.mark.parametrize("text", ["no", "Aiwa", "kwete", "hatshi", "cancel"])
def test_decline_words(text: str) -> None:
    assert is_decline(text)


# --- safety ---------------------------------------------------------------------------


async def test_pin_is_blocked_before_any_model_call(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str, spy: SpyProvider
) -> None:
    data = await _send(client, demo_phone, "my ecocash pin is 4829")
    assert data["blocked_for_safety"] is True
    assert "Never share PINs" in data["reply"]
    assert spy.seen == []
    assert (await db_session.execute(select(Message))).scalars().all() == []


async def test_sensitive_warning_uses_the_trader_language(
    client: AsyncClient, demo_phone: str
) -> None:
    await _send(client, demo_phone, "ndatengesa madomasi $12")
    blocked = await _send(client, demo_phone, "pin 4829")
    assert blocked["blocked_for_safety"] is True
    assert blocked["reply"].startswith("Chenjedzo")


async def test_a_pin_never_counts_as_a_delete_confirmation(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    await _send(client, demo_phone, "sold tomatoes $12")
    await _send(client, demo_phone, "delete my data")
    await _send(client, demo_phone, "yes my pin is 4829")
    await _send(client, demo_phone, "yes")
    assert len((await db_session.execute(select(Trader))).scalars().all()) == 1


async def test_statement_reply_has_pdf_link_and_scam_warning(
    client: AsyncClient, demo_phone: str
) -> None:
    await _send(client, demo_phone, "sold tomatoes $20")
    data = await _send(client, demo_phone, "statement")
    assert f"/api/statements/share/{data['share_token']}/pdf" in data["reply"]
    assert data["reply"].endswith("Creditledger will never ask for your PIN.")

    await _send(client, demo_phone, "language sn")
    shona = (await _send(client, demo_phone, "gwaro"))["reply"]
    assert shona.endswith("Creditledger haimbofi yakakumbira PIN yako.")


async def test_webchat_simulator_is_not_rate_limited(client: AsyncClient, demo_phone: str) -> None:
    for _ in range(20):
        assert not (await _send(client, demo_phone, "today"))["blocked_for_safety"]


def test_rate_limiter_windows() -> None:
    limiter = RateLimiter(windows=((3, 60.0), (5, 3600.0)))
    assert all(limiter.allow("a", now=t) for t in (0, 1, 2))
    assert limiter.allow("a", now=3) is False  # minute window full
    assert limiter.allow("b", now=3) is True  # other keys unaffected
    assert limiter.allow("a", now=60.5) is True  # oldest left the minute window
    assert limiter.allow("a", now=200) is True
    assert limiter.allow("a", now=300) is False  # hour window full
    assert limiter.allow("a", now=3600.5) is True


def test_rate_limiter_is_bounded() -> None:
    limiter = RateLimiter(windows=((1, 60.0),), max_keys=2)
    for i, key in enumerate("abc"):
        assert limiter.allow(key, now=i)
    # "a" was evicted to make room, so it starts fresh.
    assert limiter.allow("a", now=3) is True


# --- help -----------------------------------------------------------------------------


@pytest.mark.parametrize(
    ("text", "expected"),
    [("help", "Creditledger Help"), ("rubatsiro", "Rubatsiro"), ("usizo", "Usizo")],
)
async def test_help_lists_every_command(
    client: AsyncClient, demo_phone: str, text: str, expected: str
) -> None:
    reply = (await _send(client, demo_phone, text))["reply"]
    assert expected in reply
    for word in ("undo", "today", "week", "statement", "language sn"):
        assert word in reply


# --- provider outage --------------------------------------------------------------------


class BrokeProvider(MockProvider):
    """A provider whose account has run out of credit: every model call fails."""

    async def moderate(self, text: str):  # type: ignore[no-untyped-def]
        raise LLMQuotaExhaustedError("402")

    async def extract(self, text: str, earlier_text: str | None = None):  # type: ignore[no-untyped-def]
        raise LLMQuotaExhaustedError("402")

    async def complete(self, *args, **kwargs):  # type: ignore[no-untyped-def]
        raise LLMQuotaExhaustedError("402")


async def test_commands_work_without_the_model_provider(
    client: AsyncClient, demo_phone: str
) -> None:
    await _send(client, demo_phone, "sold tomatoes $12")
    app.dependency_overrides[get_llm_provider] = lambda: BrokeProvider()

    assert "Creditledger Help" in (await _send(client, demo_phone, "help"))["reply"]
    assert "$12" in (await _send(client, demo_phone, "today"))["reply"]
    assert (await _send(client, demo_phone, "statement"))["share_token"]
    week = (await _send(client, demo_phone, "week"))["reply"]
    assert week.startswith("Weekly") and "$12" in week
    assert "budget" in (await _send(client, demo_phone, "sold onions $5"))["reply"]
