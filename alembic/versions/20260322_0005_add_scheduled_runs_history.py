"""add scheduled runs history

Revision ID: 20260322_0005
Revises: 20260322_0004
Create Date: 2026-03-22 16:40:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260322_0005"
down_revision = "20260322_0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scheduled_forecast_run_histories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("forecast_run_id", sa.Integer(), nullable=False),
        sa.Column("operation_status", sa.String(length=20), nullable=False),
        sa.Column("municipios_tentados", sa.Integer(), nullable=False),
        sa.Column("municipios_inseridos", sa.Integer(), nullable=False),
        sa.Column("total_registros_salvos", sa.Integer(), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(
            ["forecast_run_id"],
            ["forecast_runs.id"],
            name=op.f("fk_scheduled_forecast_run_histories_forecast_run_id_forecast_runs"),
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scheduled_forecast_run_histories")),
        sa.UniqueConstraint(
            "forecast_run_id",
            name="uq_scheduled_forecast_run_histories_forecast_run_id",
        ),
    )
    op.create_index(
        op.f("ix_scheduled_forecast_run_histories_forecast_run_id"),
        "scheduled_forecast_run_histories",
        ["forecast_run_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_forecast_run_histories_operation_status"),
        "scheduled_forecast_run_histories",
        ["operation_status"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_scheduled_forecast_run_histories_operation_status"),
        table_name="scheduled_forecast_run_histories",
    )
    op.drop_index(
        op.f("ix_scheduled_forecast_run_histories_forecast_run_id"),
        table_name="scheduled_forecast_run_histories",
    )
    op.drop_table("scheduled_forecast_run_histories")
