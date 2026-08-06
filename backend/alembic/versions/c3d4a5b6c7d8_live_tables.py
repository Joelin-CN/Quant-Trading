"""add live tables (placeholder / gated)

Revision ID: c3d4a5b6c7d8
Revises: ab3d9f1c2e01
Create Date: 2026-08-06 23:55:00.000000
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "c3d4a5b6c7d8"
down_revision: Union[str, None] = "ab3d9f1c2e01"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "live_account",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("initial_capital", sa.Float(), nullable=False),
        sa.Column("cash", sa.Float(), nullable=False),
        sa.Column("equity", sa.Float(), nullable=False),
        sa.Column("nav", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_table(
        "live_positions",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("symbol", sa.String(length=10), nullable=False),
        sa.Column("symbol_name", sa.String(length=64), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("avg_cost", sa.Float(), nullable=False),
        sa.Column("market_price", sa.Float(), nullable=False),
        sa.Column("stop_loss_price", sa.Float(), nullable=False),
        sa.Column("updated_at", sa.DateTime(), nullable=False),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_live_positions_symbol"), "live_positions", ["symbol"], unique=True)
    op.create_table(
        "live_orders",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("signal_id", sa.Integer(), nullable=True),
        sa.Column("symbol", sa.String(length=10), nullable=False),
        sa.Column("side", sa.String(length=10), nullable=False),
        sa.Column("price", sa.Float(), nullable=False),
        sa.Column("qty", sa.Integer(), nullable=False),
        sa.Column("fee", sa.Float(), nullable=False),
        sa.Column("status", sa.String(length=16), nullable=False),
        sa.Column("created_at", sa.DateTime(), nullable=False),
        sa.Column("filled_at", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["signal_id"], ["signals.id"]),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(op.f("ix_live_orders_signal_id"), "live_orders", ["signal_id"], unique=False)
    op.create_index(op.f("ix_live_orders_status"), "live_orders", ["status"], unique=False)
    op.create_index(op.f("ix_live_orders_created_at"), "live_orders", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_live_orders_created_at"), table_name="live_orders")
    op.drop_index(op.f("ix_live_orders_status"), table_name="live_orders")
    op.drop_index(op.f("ix_live_orders_signal_id"), table_name="live_orders")
    op.drop_table("live_orders")
    op.drop_index(op.f("ix_live_positions_symbol"), table_name="live_positions")
    op.drop_table("live_positions")
    op.drop_table("live_account")
