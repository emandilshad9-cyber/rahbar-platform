"""add_macro_signals_table

Revision ID: b2c3d4e5f6a7
Revises: a1b2c3d4e5f6
Create Date: 2026-12-31 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "b2c3d4e5f6a7"
down_revision: str | Sequence[str] | None = "a1b2c3d4e5f6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE TYPE macrorisklevel AS ENUM "
        "('STABLE', 'ELEVATED_VOLATILITY', 'GEOPOLITICAL_STRESS')"
    )
    op.execute("CREATE TYPE macrosignalstatus AS ENUM ('STAGED', 'ACTIVE', 'EXPIRED', 'ARCHIVED')")

    op.create_table(
        "macro_signals",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=255), nullable=False),
        sa.Column("summary", sa.Text(), nullable=False),
        sa.Column("source_name", sa.String(length=160), nullable=False),
        sa.Column("source_url", sa.String(length=500), nullable=True),
        sa.Column(
            "risk_level",
            postgresql.ENUM(
                "STABLE",
                "ELEVATED_VOLATILITY",
                "GEOPOLITICAL_STRESS",
                name="macrorisklevel",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "status",
            postgresql.ENUM(
                "STAGED",
                "ACTIVE",
                "EXPIRED",
                "ARCHIVED",
                name="macrosignalstatus",
                create_type=False,
            ),
            server_default="STAGED",
            nullable=False,
        ),
        sa.Column("effective_date", sa.Date(), nullable=False),
        sa.Column("expiry_date", sa.Date(), nullable=False),
        sa.Column("created_by", sa.UUID(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "expiry_date >= effective_date",
            name=op.f("ck_macro_signals_expiry_after_effective"),
        ),
        sa.ForeignKeyConstraint(
            ["created_by"],
            ["users.id"],
            name=op.f("fk_macro_signals_created_by_users"),
            ondelete="RESTRICT",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_macro_signals")),
    )
    op.create_index("ix_macro_signals_status", "macro_signals", ["status"], unique=False)
    op.create_index("ix_macro_signals_expiry_date", "macro_signals", ["expiry_date"], unique=False)
    op.create_index("ix_macro_signals_risk_level", "macro_signals", ["risk_level"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_macro_signals_risk_level", table_name="macro_signals")
    op.drop_index("ix_macro_signals_expiry_date", table_name="macro_signals")
    op.drop_index("ix_macro_signals_status", table_name="macro_signals")
    op.drop_table("macro_signals")

    op.execute("DROP TYPE IF EXISTS macrosignalstatus")
    op.execute("DROP TYPE IF EXISTS macrorisklevel")
