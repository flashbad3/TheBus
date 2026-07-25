"""Initial schema: transit, journey, payment, ticket, planner cache."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0001_initial"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("phone", sa.String(32), nullable=False, unique=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "stops",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("lat", sa.Float(), nullable=False),
        sa.Column("lng", sa.Float(), nullable=False),
    )
    op.create_table(
        "routes",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("code", sa.String(64), nullable=False, unique=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("config_version", sa.Integer(), nullable=False, server_default="1"),
    )
    op.create_table(
        "route_stops",
        sa.Column("route_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("routes.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("stop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stops.id", ondelete="CASCADE"), primary_key=True),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.UniqueConstraint("route_id", "stop_id", name="uq_route_stop"),
    )
    op.create_table(
        "route_aliases",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("google_line_name", sa.String(255), nullable=False, unique=True),
        sa.Column("route_code", sa.String(64), nullable=False),
    )
    op.create_table(
        "buses",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("bus_code", sa.String(64), nullable=False, unique=True),
        sa.Column("route_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("routes.id"), nullable=False),
        sa.Column("active", sa.Boolean(), nullable=False, server_default=sa.text("true")),
    )
    op.create_table(
        "fares",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("route_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("routes.id"), nullable=False),
        sa.Column("from_stop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stops.id"), nullable=False),
        sa.Column("to_stop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stops.id"), nullable=False),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.UniqueConstraint("route_id", "from_stop_id", "to_stop_id", name="uq_fare_pair"),
    )
    op.create_table(
        "journeys",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("origin_stop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stops.id"), nullable=True),
        sa.Column("destination_stop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stops.id"), nullable=True),
        sa.Column("total_amount_paise", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
    )
    op.create_table(
        "journey_legs",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("journey_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("journeys.id", ondelete="CASCADE"), nullable=False),
        sa.Column("sequence", sa.Integer(), nullable=False),
        sa.Column("leg_type", sa.String(16), nullable=False),
        sa.Column("route_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("routes.id"), nullable=True),
        sa.Column("bus_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("buses.id"), nullable=True),
        sa.Column("from_stop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stops.id"), nullable=True),
        sa.Column("to_stop_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("stops.id"), nullable=True),
        sa.Column("amount_paise", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("walk_meters", sa.Integer(), nullable=True),
        sa.Column("walk_seconds", sa.Integer(), nullable=True),
        sa.Column("polyline", sa.Text(), nullable=True),
        sa.Column("instructions", sa.Text(), nullable=False, server_default=""),
        sa.Column("external_ref", sa.String(128), nullable=True),
        sa.Column("google_line_name", sa.String(255), nullable=True),
    )
    op.create_table(
        "payments",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("journey_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("journeys.id"), nullable=False, unique=True),
        sa.Column("razorpay_order_id", sa.String(128), nullable=False),
        sa.Column("razorpay_payment_id", sa.String(128), nullable=True),
        sa.Column("amount_paise", sa.Integer(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("signature_ok", sa.Boolean(), nullable=False, server_default=sa.text("false")),
    )
    op.create_index("ix_payments_razorpay_order_id", "payments", ["razorpay_order_id"])
    op.create_table(
        "tickets",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("journey_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("journeys.id"), nullable=False, unique=True),
        sa.Column("ticket_number", sa.String(64), nullable=False, unique=True),
        sa.Column("total_amount_paise", sa.Integer(), nullable=False),
        sa.Column("qr_payload", sa.Text(), nullable=False),
        sa.Column("status", sa.String(32), nullable=False),
        sa.Column("booked_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("valid_until", sa.DateTime(timezone=True), nullable=False),
    )
    op.create_index("ix_tickets_status_valid", "tickets", ["status", "valid_until"])
    op.create_table(
        "config_imports",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("source", sa.String(255), nullable=False),
        sa.Column("config_version", sa.Integer(), nullable=False),
        sa.Column("imported_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("row_counts", sa.JSON(), nullable=False),
    )
    op.create_table(
        "planner_cache",
        sa.Column("id", postgresql.UUID(as_uuid=True), primary_key=True),
        sa.Column("cache_key", sa.String(128), nullable=False, unique=True),
        sa.Column("plan_json", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("planner_cache")
    op.drop_table("config_imports")
    op.drop_index("ix_tickets_status_valid", table_name="tickets")
    op.drop_table("tickets")
    op.drop_index("ix_payments_razorpay_order_id", table_name="payments")
    op.drop_table("payments")
    op.drop_table("journey_legs")
    op.drop_table("journeys")
    op.drop_table("fares")
    op.drop_table("buses")
    op.drop_table("route_aliases")
    op.drop_table("route_stops")
    op.drop_table("routes")
    op.drop_table("stops")
    op.drop_table("users")
