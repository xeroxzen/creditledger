import asyncio
import random
from datetime import UTC, datetime, timedelta
from decimal import Decimal

from sqlalchemy import select

from config import get_settings
from database import AsyncSessionLocal
from models import Message, Trader, Transaction
from services.ledger import create_monthly_statement
from services.safety import hash_phone

DEMO_PHONE = "+263771000001"

DAILY_TEMPLATES: list[tuple[str, str, float, float, str, str | None]] = [
    ("sale", "tomatoes", 10.0, 22.0, "USD", None),
    ("sale", "onions", 5.0, 12.0, "USD", None),
    ("sale", "vegetables", 4.0, 9.0, "USD", None),
    ("sale", "bananas", 6.0, 14.0, "USD", None),
    ("sale", "eggs", 4.0, 10.0, "USD", None),
    ("sale", "bread", 60.0, 140.0, "ZiG", None),
    ("expense", "transport", 2.0, 4.0, "USD", "Kombi"),
    ("expense", "table fee", 2.0, 3.0, "USD", "City Council"),
    ("expense", "plastic bags", 40.0, 90.0, "ZiG", "Mbare"),
]


async def seed_demo_data() -> None:
    settings = get_settings()
    p_hash = hash_phone(DEMO_PHONE, settings.phone_hash_salt)

    async with AsyncSessionLocal() as db:
        res = await db.execute(select(Trader).where(Trader.phone_hash == p_hash))
        trader = res.scalar_one_or_none()
        if trader is not None:
            tx_check = await db.execute(
                select(Transaction).where(Transaction.trader_id == trader.id).limit(1)
            )
            if tx_check.scalar_one_or_none() is not None:
                print(f"Demo trader '{trader.name}' already seeded (id={trader.id}).")
                return
        else:
            trader = Trader(
                phone_hash=p_hash,
                name="Mai Chipo's Market Stall",
                language="sn",
                business_type="market_vendor",
                consent_opt_in=True,
                consent_opt_in_at=datetime.now(UTC) - timedelta(days=31),
                consent_lender_share=True,
            )
            db.add(trader)
            await db.commit()
            await db.refresh(trader)

        rng = random.Random(2026)
        now = datetime.now(UTC)

        # Generate 30 days of realistic market vendor cashflows (26 active trading days)
        count = 0
        for days_ago in range(29, -1, -1):
            # Rest on some Sundays to look realistic
            day_dt = now - timedelta(days=days_ago)
            if day_dt.weekday() == 6 and days_ago % 2 == 0:
                continue

            # Restock at Mbare every 3 days
            if days_ago % 3 == 0:
                stock_amt = Decimal(str(round(rng.uniform(22.0, 38.0), 2)))
                stock_ts = min(day_dt.replace(hour=6, minute=30), now - timedelta(minutes=30))
                db.add(
                    Transaction(
                        trader_id=trader.id,
                        tx_type="purchase",
                        item="tomatoes & veg stock",
                        quantity=float(rng.randint(2, 4)),
                        amount=stock_amt,
                        currency="USD",
                        counterparty="Mbare Musika",
                        confidence=0.95,
                        occurred_at=stock_ts,
                    )
                )
                count += 1

            # 2-4 daily sales & expenses
            picks = rng.sample(DAILY_TEMPLATES, k=rng.randint(3, 5))
            for idx, (tx_type, item, lo, hi, curr, cp) in enumerate(picks):
                amt = Decimal(str(round(rng.uniform(lo, hi), 2)))
                tx_ts = min(
                    day_dt.replace(hour=9 + idx * 2, minute=rng.randint(0, 50)),
                    now - timedelta(minutes=15 + idx),
                )
                db.add(
                    Transaction(
                        trader_id=trader.id,
                        tx_type=tx_type,
                        item=item,
                        quantity=None,
                        amount=amt,
                        currency=curr,
                        counterparty=cp,
                        confidence=0.93,
                        occurred_at=tx_ts,
                    )
                )
                count += 1

        # Add a welcoming chat history sample
        db.add_all(
            [
                Message(
                    trader_id=trader.id,
                    channel="webchat",
                    direction="inbound",
                    raw_text="ndatengesa madomasi $15 ne hanyanisi $6",
                    was_voice_note=False,
                    language_detected="sn",
                    created_at=now - timedelta(hours=3),
                ),
                Message(
                    trader_id=trader.id,
                    channel="webchat",
                    direction="outbound",
                    raw_text="Recorded: sale, tomatoes, $15.00; sale, onions, $6.00 ✅. Pindura 'undo' kana 'dzosa' kuti ugadzire.",
                    was_voice_note=False,
                    language_detected="sn",
                    created_at=now - timedelta(hours=3) + timedelta(seconds=2),
                ),
            ]
        )
        await db.commit()

        stmt, _ = await create_monthly_statement(db, trader, days=30)
        print(
            f"Seeded demo trader '{trader.name}' (id={trader.id}) with {count} transactions "
            f"and statement {stmt.id}."
        )


if __name__ == "__main__":
    asyncio.run(seed_demo_data())
