"""add ingestion reliability tracking

Revision ID: 20260322_0003
Revises: 20260322_0002
Create Date: 2026-03-22 14:58:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260322_0003"
down_revision = "20260322_0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("forecast_runs", sa.Column("total_municipios_sucesso", sa.Integer(), nullable=False, server_default="0"))
    op.add_column("forecast_runs", sa.Column("total_municipios_falha", sa.Integer(), nullable=False, server_default="0"))
    op.alter_column("forecast_runs", "total_municipios_sucesso", server_default=None)
    op.alter_column("forecast_runs", "total_municipios_falha", server_default=None)

    op.create_table(
        "forecast_run_failures",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("municipio_id", sa.Integer(), nullable=False),
        sa.Column("codigo_ibge", sa.String(length=7), nullable=False),
        sa.Column("municipio_nome", sa.String(length=120), nullable=False),
        sa.Column("uf", sa.String(length=2), nullable=False),
        sa.Column("attempts", sa.Integer(), nullable=False),
        sa.Column("retry_passes", sa.Integer(), nullable=False),
        sa.Column("transient", sa.Boolean(), nullable=False),
        sa.Column("resolved", sa.Boolean(), nullable=False),
        sa.Column("last_error", sa.Text(), nullable=False),
        sa.Column("first_failed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("last_failed_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolved_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["municipio_id"], ["municipios.id"], name=op.f("fk_forecast_run_failures_municipio_id_municipios")),
        sa.ForeignKeyConstraint(["run_id"], ["forecast_runs.id"], name=op.f("fk_forecast_run_failures_run_id_forecast_runs")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecast_run_failures")),
        sa.UniqueConstraint("run_id", "municipio_id", name="uq_forecast_run_failures_run_municipio"),
    )
    op.create_index(op.f("ix_forecast_run_failures_codigo_ibge"), "forecast_run_failures", ["codigo_ibge"], unique=False)
    op.create_index(op.f("ix_forecast_run_failures_municipio_id"), "forecast_run_failures", ["municipio_id"], unique=False)
    op.create_index(op.f("ix_forecast_run_failures_resolved"), "forecast_run_failures", ["resolved"], unique=False)
    op.create_index(op.f("ix_forecast_run_failures_run_id"), "forecast_run_failures", ["run_id"], unique=False)
    op.create_index(op.f("ix_forecast_run_failures_uf"), "forecast_run_failures", ["uf"], unique=False)


def downgrade() -> None:
    op.drop_index(op.f("ix_forecast_run_failures_uf"), table_name="forecast_run_failures")
    op.drop_index(op.f("ix_forecast_run_failures_run_id"), table_name="forecast_run_failures")
    op.drop_index(op.f("ix_forecast_run_failures_resolved"), table_name="forecast_run_failures")
    op.drop_index(op.f("ix_forecast_run_failures_municipio_id"), table_name="forecast_run_failures")
    op.drop_index(op.f("ix_forecast_run_failures_codigo_ibge"), table_name="forecast_run_failures")
    op.drop_table("forecast_run_failures")
    op.drop_column("forecast_runs", "total_municipios_falha")
    op.drop_column("forecast_runs", "total_municipios_sucesso")
