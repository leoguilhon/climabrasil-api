"""add scheduled cleanup history

Revision ID: 20260323_0006
Revises: 20260322_0005
Create Date: 2026-03-23 12:30:00
"""

from alembic import op
import sqlalchemy as sa


revision = "20260323_0006"
down_revision = "20260322_0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "scheduled_cleanup_histories",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("operation_status", sa.String(length=20), nullable=False),
        sa.Column("retention_days", sa.Integer(), nullable=False),
        sa.Column("cutoff_date", sa.Date(), nullable=False),
        sa.Column("registros_candidatos", sa.Integer(), nullable=False),
        sa.Column("registros_removidos", sa.Integer(), nullable=False),
        sa.Column("skipped", sa.Boolean(), nullable=False),
        sa.Column("min_date_antes", sa.Date(), nullable=True),
        sa.Column("max_date_antes", sa.Date(), nullable=True),
        sa.Column("min_date_depois", sa.Date(), nullable=True),
        sa.Column("max_date_depois", sa.Date(), nullable=True),
        sa.Column("started_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finished_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.text("now()"), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_scheduled_cleanup_histories")),
    )
    op.create_index(
        op.f("ix_scheduled_cleanup_histories_cutoff_date"),
        "scheduled_cleanup_histories",
        ["cutoff_date"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_cleanup_histories_operation_status"),
        "scheduled_cleanup_histories",
        ["operation_status"],
        unique=False,
    )
    op.create_index(
        op.f("ix_scheduled_cleanup_histories_skipped"),
        "scheduled_cleanup_histories",
        ["skipped"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(op.f("ix_scheduled_cleanup_histories_skipped"), table_name="scheduled_cleanup_histories")
    op.drop_index(op.f("ix_scheduled_cleanup_histories_operation_status"), table_name="scheduled_cleanup_histories")
    op.drop_index(op.f("ix_scheduled_cleanup_histories_cutoff_date"), table_name="scheduled_cleanup_histories")
    op.drop_table("scheduled_cleanup_histories")
