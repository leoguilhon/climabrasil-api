"""add ingestion observability fields

Revision ID: 20260322_0004
Revises: 20260322_0003
Create Date: 2026-03-22 16:10:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260322_0004"
down_revision = "20260322_0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("forecast_runs", sa.Column("requested_days", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("forecast_runs", sa.Column("target_scope", sa.String(length=30), nullable=False, server_default="all"))
    op.add_column("forecast_runs", sa.Column("target_scope_value", sa.String(length=120), nullable=True))
    op.add_column("forecast_runs", sa.Column("total_municipios_alvo", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("forecast_runs", sa.Column("progress_percent", sa.Float(), nullable=False, server_default="0"))
    op.add_column("forecast_runs", sa.Column("status_message", sa.String(length=255), nullable=True))
    op.add_column("forecast_runs", sa.Column("last_heartbeat_at", sa.DateTime(timezone=True), nullable=True))

    op.alter_column("forecast_runs", "requested_days", server_default=None)
    op.alter_column("forecast_runs", "target_scope", server_default=None)
    op.alter_column("forecast_runs", "total_municipios_alvo", server_default=None)
    op.alter_column("forecast_runs", "progress_percent", server_default=None)


def downgrade() -> None:
    op.drop_column("forecast_runs", "last_heartbeat_at")
    op.drop_column("forecast_runs", "status_message")
    op.drop_column("forecast_runs", "progress_percent")
    op.drop_column("forecast_runs", "total_municipios_alvo")
    op.drop_column("forecast_runs", "target_scope_value")
    op.drop_column("forecast_runs", "target_scope")
    op.drop_column("forecast_runs", "requested_days")
