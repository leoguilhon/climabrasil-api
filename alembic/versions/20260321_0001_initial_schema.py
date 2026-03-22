"""initial schema

Revision ID: 20260321_0001
Revises:
Create Date: 2026-03-21 22:45:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260321_0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "forecast_runs",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("provider", sa.String(length=50), nullable=False),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("status", sa.String(length=20), nullable=False),
        sa.Column("total_municipios_processados", sa.Integer(), nullable=False),
        sa.Column("total_registros_salvos", sa.Integer(), nullable=False),
        sa.Column("erro", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_forecast_runs")),
    )
    op.create_index(op.f("ix_forecast_runs_provider"), "forecast_runs", ["provider"], unique=False)
    op.create_index(op.f("ix_forecast_runs_status"), "forecast_runs", ["status"], unique=False)

    op.create_table(
        "municipios",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("codigo_ibge", sa.String(length=7), nullable=False),
        sa.Column("nome", sa.String(length=120), nullable=False),
        sa.Column("uf", sa.String(length=2), nullable=False),
        sa.Column("latitude", sa.Float(), nullable=False),
        sa.Column("longitude", sa.Float(), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_municipios")),
    )
    op.create_index(op.f("ix_municipios_codigo_ibge"), "municipios", ["codigo_ibge"], unique=True)
    op.create_index(op.f("ix_municipios_nome"), "municipios", ["nome"], unique=False)
    op.create_index("ix_municipios_nome_uf", "municipios", ["nome", "uf"], unique=False)
    op.create_index("ix_municipios_uf", "municipios", ["uf"], unique=False)

    op.create_table(
        "daily_forecasts",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("municipio_id", sa.Integer(), nullable=False),
        sa.Column("run_id", sa.Integer(), nullable=False),
        sa.Column("forecast_date", sa.Date(), nullable=False),
        sa.Column("temp_min", sa.Float(), nullable=True),
        sa.Column("temp_max", sa.Float(), nullable=True),
        sa.Column("precipitation_sum_mm", sa.Float(), nullable=True),
        sa.Column("precipitation_probability_max", sa.Integer(), nullable=True),
        sa.Column("wind_speed_max", sa.Float(), nullable=True),
        sa.Column("weather_code", sa.Integer(), nullable=True),
        sa.Column("source_provider", sa.String(length=50), nullable=False),
        sa.Column("collected_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.ForeignKeyConstraint(["municipio_id"], ["municipios.id"], name=op.f("fk_daily_forecasts_municipio_id_municipios")),
        sa.ForeignKeyConstraint(["run_id"], ["forecast_runs.id"], name=op.f("fk_daily_forecasts_run_id_forecast_runs")),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_daily_forecasts")),
        sa.UniqueConstraint(
            "municipio_id",
            "forecast_date",
            "source_provider",
            name="uq_daily_forecasts_municipio_date_provider",
        ),
    )
    op.create_index(op.f("ix_daily_forecasts_run_id"), "daily_forecasts", ["run_id"], unique=False)
    op.create_index(op.f("ix_daily_forecasts_source_provider"), "daily_forecasts", ["source_provider"], unique=False)
    op.create_index("ix_daily_forecasts_forecast_date", "daily_forecasts", ["forecast_date"], unique=False)
    op.create_index(
        "ix_daily_forecasts_municipio_forecast_date",
        "daily_forecasts",
        ["municipio_id", "forecast_date"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index("ix_daily_forecasts_municipio_forecast_date", table_name="daily_forecasts")
    op.drop_index("ix_daily_forecasts_forecast_date", table_name="daily_forecasts")
    op.drop_index(op.f("ix_daily_forecasts_source_provider"), table_name="daily_forecasts")
    op.drop_index(op.f("ix_daily_forecasts_run_id"), table_name="daily_forecasts")
    op.drop_table("daily_forecasts")
    op.drop_index("ix_municipios_uf", table_name="municipios")
    op.drop_index("ix_municipios_nome_uf", table_name="municipios")
    op.drop_index(op.f("ix_municipios_nome"), table_name="municipios")
    op.drop_index(op.f("ix_municipios_codigo_ibge"), table_name="municipios")
    op.drop_table("municipios")
    op.drop_index(op.f("ix_forecast_runs_status"), table_name="forecast_runs")
    op.drop_index(op.f("ix_forecast_runs_provider"), table_name="forecast_runs")
    op.drop_table("forecast_runs")
