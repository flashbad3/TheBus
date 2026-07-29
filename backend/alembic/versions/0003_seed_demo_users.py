"""Seed demo users from config/demo_users.csv (idempotent)."""

from pathlib import Path
from typing import Sequence, Union

from alembic import op
from sqlalchemy.orm import Session

revision: str = "0003_seed_users"
down_revision: Union[str, None] = "0002_user_auth"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Import inside upgrade so Alembic env has app on path
    from app.services.user_seed import seed_users_from_csv

    root = Path(__file__).resolve().parents[3]  # repo root (alembic/versions → backend → repo)
    csv_path = root / "config" / "demo_users.csv"
    bind = op.get_bind()
    session = Session(bind=bind)
    try:
        seed_users_from_csv(session, csv_path, commit=False)
    finally:
        session.close()


def downgrade() -> None:
    op.execute("DELETE FROM users WHERE username = 'demo'")
