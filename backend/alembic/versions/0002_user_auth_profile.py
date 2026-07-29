"""Add username/password profile fields and payment.user_id."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0002_user_auth"
down_revision: Union[str, None] = "0001_initial"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column("users", sa.Column("username", sa.String(64), nullable=True))
    op.add_column("users", sa.Column("password_hash", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("display_name", sa.String(128), nullable=True))
    op.add_column("users", sa.Column("email", sa.String(255), nullable=True))
    op.add_column("users", sa.Column("bio", sa.Text(), nullable=True))
    op.create_index("ix_users_username", "users", ["username"], unique=True)

    op.add_column(
        "payments",
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=True),
    )
    op.create_foreign_key(
        "fk_payments_user_id",
        "payments",
        "users",
        ["user_id"],
        ["id"],
    )
    op.create_index("ix_payments_user_id", "payments", ["user_id"])

    # Backfill payment.user_id from journey.user_id
    op.execute(
        """
        UPDATE payments AS p
        SET user_id = j.user_id
        FROM journeys AS j
        WHERE p.journey_id = j.id AND p.user_id IS NULL
        """
    )


def downgrade() -> None:
    op.drop_index("ix_payments_user_id", table_name="payments")
    op.drop_constraint("fk_payments_user_id", "payments", type_="foreignkey")
    op.drop_column("payments", "user_id")
    op.drop_index("ix_users_username", table_name="users")
    op.drop_column("users", "bio")
    op.drop_column("users", "email")
    op.drop_column("users", "display_name")
    op.drop_column("users", "password_hash")
    op.drop_column("users", "username")
