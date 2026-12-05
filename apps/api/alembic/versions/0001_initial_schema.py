"""initial schema

Revision ID: 0001_initial_schema
Revises:
Create Date: 2026-12-05 14:35:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0001_initial_schema"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "traders",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("phone_hash", sa.String(length=64), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("language", sa.String(length=10), nullable=False),
        sa.Column("business_type", sa.String(length=80), nullable=False),
        sa.Column("consent_opt_in", sa.Boolean(), nullable=False),
        sa.Column("consent_opt_in_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("consent_lender_share", sa.Boolean(), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_traders_phone_hash", "traders", ["phone_hash"], unique=True)

    op.create_table(
        "messages",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trader_id", sa.String(length=36), nullable=False),
        sa.Column("channel", sa.String(length=32), nullable=False),
        sa.Column("direction", sa.String(length=16), nullable=False),
        sa.Column("raw_text", sa.Text(), nullable=False),
        sa.Column("was_voice_note", sa.Boolean(), nullable=False),
        sa.Column("language_detected", sa.String(length=10), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["trader_id"], ["traders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_messages_trader_id", "messages", ["trader_id"], unique=False)

    op.create_table(
        "transactions",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trader_id", sa.String(length=36), nullable=False),
        sa.Column("source_message_id", sa.String(length=36), nullable=True),
        sa.Column("tx_type", sa.String(length=20), nullable=False),
        sa.Column("item", sa.String(length=160), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=True),
        sa.Column("amount", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("currency", sa.String(length=8), nullable=False),
        sa.Column("counterparty", sa.String(length=120), nullable=True),
        sa.Column("confidence", sa.Float(), nullable=False),
        sa.Column("is_edited", sa.Boolean(), nullable=False),
        sa.Column(
            "occurred_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["source_message_id"], ["messages.id"], ondelete="SET NULL"),
        sa.ForeignKeyConstraint(["trader_id"], ["traders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_transactions_trader_id", "transactions", ["trader_id"], unique=False)
    op.create_index("ix_transactions_occurred_at", "transactions", ["occurred_at"], unique=False)

    op.create_table(
        "statements",
        sa.Column("id", sa.String(length=36), nullable=False),
        sa.Column("trader_id", sa.String(length=36), nullable=False),
        sa.Column("period_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("period_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("total_income_usd", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_expenses_usd", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("net_usd", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_income_zig", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("total_expenses_zig", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("net_zig", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("active_trading_days", sa.Integer(), nullable=False),
        sa.Column("share_token", sa.String(length=64), nullable=False),
        sa.Column("share_expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("now()"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(["trader_id"], ["traders.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index("ix_statements_trader_id", "statements", ["trader_id"], unique=False)
    op.create_index("ix_statements_share_token", "statements", ["share_token"], unique=True)


def downgrade() -> None:
    op.drop_index("ix_statements_share_token", table_name="statements")
    op.drop_index("ix_statements_trader_id", table_name="statements")
    op.drop_table("statements")
    op.drop_index("ix_transactions_occurred_at", table_name="transactions")
    op.drop_index("ix_transactions_trader_id", table_name="transactions")
    op.drop_table("transactions")
    op.drop_index("ix_messages_trader_id", table_name="messages")
    op.drop_table("messages")
    op.drop_index("ix_traders_phone_hash", table_name="traders")
    op.drop_table("traders")
