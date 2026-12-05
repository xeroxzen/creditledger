"""mark clarifying questions with the message they ask about

Revision ID: 0002_clarifies_message_id
Revises: 0001_initial_schema
Create Date: 2026-12-05 18:10:00
"""

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0002_clarifies_message_id"
down_revision: str | None = "0001_initial_schema"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

FK_NAME = "fk_messages_clarifies_message_id_messages"


def upgrade() -> None:
    # Set only on an outbound clarifying question: the inbound message it asks about.
    with op.batch_alter_table("messages") as batch_op:
        batch_op.add_column(sa.Column("clarifies_message_id", sa.String(length=36), nullable=True))
        batch_op.create_foreign_key(
            FK_NAME, "messages", ["clarifies_message_id"], ["id"], ondelete="SET NULL"
        )


def downgrade() -> None:
    with op.batch_alter_table("messages") as batch_op:
        batch_op.drop_constraint(FK_NAME, type_="foreignkey")
        batch_op.drop_column("clarifies_message_id")
