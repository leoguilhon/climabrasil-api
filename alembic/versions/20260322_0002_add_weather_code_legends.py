"""add weather code legends

Revision ID: 20260322_0002
Revises: 20260321_0001
Create Date: 2026-03-22 10:30:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260322_0002"
down_revision = "20260321_0001"
branch_labels = None
depends_on = None


weather_code_legends = sa.table(
    "weather_code_legends",
    sa.column("code", sa.Integer),
    sa.column("descricao", sa.String),
)


def upgrade() -> None:
    op.create_table(
        "weather_code_legends",
        sa.Column("code", sa.Integer(), nullable=False),
        sa.Column("descricao", sa.String(length=120), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("code", name=op.f("pk_weather_code_legends")),
    )
    op.bulk_insert(
        weather_code_legends,
        [
            {"code": 0, "descricao": "Ceu limpo"},
            {"code": 1, "descricao": "Predominantemente limpo"},
            {"code": 2, "descricao": "Parcialmente nublado"},
            {"code": 3, "descricao": "Encoberto"},
            {"code": 45, "descricao": "Nevoeiro"},
            {"code": 48, "descricao": "Nevoeiro com geada"},
            {"code": 51, "descricao": "Garoa fraca"},
            {"code": 53, "descricao": "Garoa moderada"},
            {"code": 55, "descricao": "Garoa intensa"},
            {"code": 56, "descricao": "Garoa congelante fraca"},
            {"code": 57, "descricao": "Garoa congelante intensa"},
            {"code": 61, "descricao": "Chuva fraca"},
            {"code": 63, "descricao": "Chuva moderada"},
            {"code": 65, "descricao": "Chuva forte"},
            {"code": 66, "descricao": "Chuva congelante fraca"},
            {"code": 67, "descricao": "Chuva congelante forte"},
            {"code": 71, "descricao": "Neve fraca"},
            {"code": 73, "descricao": "Neve moderada"},
            {"code": 75, "descricao": "Neve forte"},
            {"code": 77, "descricao": "Graos de neve"},
            {"code": 80, "descricao": "Pancadas de chuva fracas"},
            {"code": 81, "descricao": "Pancadas de chuva moderadas"},
            {"code": 82, "descricao": "Pancadas de chuva violentas"},
            {"code": 85, "descricao": "Pancadas de neve fracas"},
            {"code": 86, "descricao": "Pancadas de neve fortes"},
            {"code": 95, "descricao": "Trovoada fraca ou moderada"},
            {"code": 96, "descricao": "Trovoada com granizo fraco"},
            {"code": 99, "descricao": "Trovoada com granizo forte"},
        ],
    )
    op.create_foreign_key(
        op.f("fk_daily_forecasts_weather_code_weather_code_legends"),
        "daily_forecasts",
        "weather_code_legends",
        ["weather_code"],
        ["code"],
    )


def downgrade() -> None:
    op.drop_constraint(
        op.f("fk_daily_forecasts_weather_code_weather_code_legends"),
        "daily_forecasts",
        type_="foreignkey",
    )
    op.drop_table("weather_code_legends")
