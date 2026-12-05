import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from models import Message, Statement, Trader, Transaction
from services.commands import parse_command


async def _send(client: AsyncClient, phone: str, text: str) -> dict:
    resp = await client.post("/channels/webchat", json={"phone": phone, "text": text})
    assert resp.status_code == 200
    return resp.json()


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("undo", "undo"),
        ("dzosa", "undo"),
        ("buyisela", "undo"),
        ("Undo!", "undo"),
        ("'undo'", "undo"),
        ("today", "today"),
        ("nhasi", "today"),
        ("lamuhla", "today"),
        ("Today?", "today"),
        ("week", "week"),
        ("vhiki", "week"),
        ("iviki", "week"),
        ("statement", "statement"),
        ("gwaro", "statement"),
        ("isitatimende", "statement"),
        ("delete my data", "delete"),
        ("dzima data rangu", "delete"),
        ("Sula  idatha yami.", "delete"),
        ("help", "help"),
        ("rubatsiro", "help"),
        ("usizo", "help"),
        ("?", "help"),
        ("YEBO", "opt_in"),
        ("sold tomatoes $12 today", None),
        ("undo the tomatoes", None),
    ],
)
def test_parse_command_aliases(text: str, expected: str | None) -> None:
    assert parse_command(text) == expected


async def test_today_reports_usd_and_zig_separately(client: AsyncClient, demo_phone: str) -> None:
    await _send(client, demo_phone, "sold tomatoes $20 and paid kombi $2")
    await _send(client, demo_phone, "sold bread ZiG 150")

    reply = (await _send(client, demo_phone, "today"))["reply"]
    assert "Today (3 entries)" in reply
    assert "USD: in $20.00, out $2.00, net $18.00" in reply
    assert "ZiG: in ZiG 150.00, out ZiG 0.00, net ZiG 150.00" in reply


async def test_today_hides_zig_when_unused_and_handles_empty_day(
    client: AsyncClient, demo_phone: str
) -> None:
    assert "Nothing recorded today" in (await _send(client, demo_phone, "today"))["reply"]

    await _send(client, demo_phone, "sold tomatoes $20")
    reply = (await _send(client, demo_phone, "today"))["reply"]
    assert "USD: in $20.00" in reply
    assert "ZiG" not in reply


async def test_shona_trader_gets_shona_command_replies(
    client: AsyncClient, demo_phone: str
) -> None:
    await _send(client, demo_phone, "ndatengesa madomasi $12")

    today = (await _send(client, demo_phone, "nhasi"))["reply"]
    assert today.startswith("Nhasi (zvinyorwa 1)")
    assert "yapinda $12.00" in today

    assert (await _send(client, demo_phone, "vhiki"))["reply"].startswith("Pfupiso yevhiki:")
    assert "Creditledger Rubatsiro" in (await _send(client, demo_phone, "rubatsiro"))["reply"]

    stmt = await _send(client, demo_phone, "gwaro")
    assert stmt["reply"].startswith("Gwaro remwedzi")
    assert stmt["share_token"] in stmt["reply"]

    assert (await _send(client, demo_phone, "dzosa"))["reply"].startswith(
        "Zvadzoswa: sale, tomatoes"
    )
    assert (await _send(client, demo_phone, "dzosa"))["reply"] == "Hapana chekudzosa."
    assert "EHE" in (await _send(client, demo_phone, "dzima data rangu"))["reply"]
    assert "zvadzimwa zvachose" in (await _send(client, demo_phone, "EHE"))["reply"]


async def test_ndebele_trader_gets_ndebele_command_replies(
    client: AsyncClient, demo_phone: str
) -> None:
    await _send(client, demo_phone, "ngithengise itamatisi $12")

    assert (await _send(client, demo_phone, "lamuhla"))["reply"].startswith("Lamuhla (")
    assert (await _send(client, demo_phone, "iviki"))["reply"].startswith("Isifinyezo seviki:")
    assert "Creditledger Usizo" in (await _send(client, demo_phone, "usizo"))["reply"]
    assert (await _send(client, demo_phone, "isitatimende"))["reply"].startswith("Isitatimende")
    assert (await _send(client, demo_phone, "buyisela"))["reply"].startswith("Kubuyiselwe:")
    assert "YEBO" in (await _send(client, demo_phone, "sula idatha yami"))["reply"]
    assert "sekusuliwe" in (await _send(client, demo_phone, "YEBO"))["reply"]


async def test_week_returns_three_insights(client: AsyncClient, demo_phone: str) -> None:
    await _send(client, demo_phone, "sold tomatoes $20")
    reply = (await _send(client, demo_phone, "week"))["reply"]
    assert reply.startswith("Weekly Insights:")
    assert reply.count("•") == 3


async def test_undo_reverses_every_entry_from_the_last_message(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    first = await _send(client, demo_phone, "sold onions $5")
    multi = await _send(
        client, demo_phone, "bought stock $30 from Mbare and paid transport ZiG 150"
    )
    assert len(multi["recorded_transaction_ids"]) == 2

    reply = (await _send(client, demo_phone, "undo"))["reply"]
    assert reply.startswith("Undone:")
    assert "$30.00" in reply and "ZiG 150.00" in reply

    remaining = (await db_session.execute(select(Transaction))).scalars().all()
    assert [tx.id for tx in remaining] == first["recorded_transaction_ids"]

    # A second undo steps back one more message, then there is nothing left.
    assert "onions" in (await _send(client, demo_phone, "undo"))["reply"]
    assert "No recent transaction" in (await _send(client, demo_phone, "undo"))["reply"]


async def test_statement_command_creates_statement_with_share_link(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    await _send(client, demo_phone, "sold tomatoes $20 and paid kombi $2")
    data = await _send(client, demo_phone, "statement")

    assert "Monthly statement ready" in data["reply"]
    assert "USD: in $20.00, out $2.00, net $18.00" in data["reply"]
    assert "Active trading days: 1" in data["reply"]
    # The link must be absolute: a relative path cannot be opened from WhatsApp.
    assert f"http://localhost:8000/api/statements/share/{data['share_token']}/pdf" in data["reply"]
    assert "expires in 72 hours" in data["reply"]
    assert (await db_session.execute(select(Statement))).scalars().one().id == data["statement_id"]


async def test_delete_my_data_removes_everything(
    client: AsyncClient, db_session: AsyncSession, demo_phone: str
) -> None:
    await _send(client, demo_phone, "sold tomatoes $20")
    await _send(client, demo_phone, "statement")

    prompt = (await _send(client, demo_phone, "delete my data"))["reply"]
    assert "Reply 'YES'" in prompt
    assert (await db_session.execute(select(Trader))).scalars().all() != []

    reply = (await _send(client, demo_phone, "yes"))["reply"]
    assert "permanently deleted" in reply.lower()

    for model in (Trader, Message, Transaction, Statement):
        assert (await db_session.execute(select(model))).scalars().all() == []


async def test_negative_net_puts_the_minus_sign_before_the_currency(
    client: AsyncClient, demo_phone: str
) -> None:
    await _send(client, demo_phone, "bought stock $30 from Mbare and paid transport ZiG 150")
    reply = (await _send(client, demo_phone, "today"))["reply"]
    assert "net -$30.00" in reply
    assert "net -ZiG 150.00" in reply


async def test_reply_language_follows_the_message_in_hand(
    client: AsyncClient, demo_phone: str
) -> None:
    await _send(client, demo_phone, "ndatengesa madomasi $12")
    assert (await _send(client, demo_phone, "nhasi"))["reply"].startswith("Nhasi")

    # Switching to English gets English back, and stays English.
    assert (await _send(client, demo_phone, "today"))["reply"].startswith("Today")
    assert (await _send(client, demo_phone, "week"))["reply"].startswith("Weekly Insights:")

    # Ndebele next.
    assert (await _send(client, demo_phone, "lamuhla"))["reply"].startswith("Lamuhla")

    # "undo" is taught to every trader, so it says nothing about language: stay in Ndebele.
    await _send(client, demo_phone, "ngithengise itamatisi $5")
    assert (await _send(client, demo_phone, "undo"))["reply"].startswith("Kubuyiselwe:")


@pytest.mark.parametrize(
    ("text", "detected", "expected"),
    [
        ("ndatengesa madomasi $12", "sn", "sn"),
        ("lamuhla", "nd", "nd"),
        ("sold tomatoes $12", "en", "en"),
        ("today", "en", "en"),
        ("undo", "en", None),
        ("statement", "en", None),
        ("$12", "en", None),
        ("ok", "en", None),
    ],
)
def test_message_language(text: str, detected: str, expected: str | None) -> None:
    from services.commands import message_language

    assert message_language(text, detected) == expected
