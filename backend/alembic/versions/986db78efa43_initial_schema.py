"""initial_schema

Revision ID: 986db78efa43
Revises:
Create Date: 2026-11-29 09:53:43.686025

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "986db78efa43"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE TYPE userrole AS ENUM ('USER', 'ADMIN')")
    op.execute("CREATE TYPE risktolerance AS ENUM ('CONSERVATIVE', 'MODERATE', 'GROWTH')")
    op.execute("CREATE TYPE horizon AS ENUM ('SHORT_TERM', 'MEDIUM_TERM', 'LONG_TERM')")
    op.execute("CREATE TYPE assetclass AS ENUM ('GOLD', 'STOCK', 'PROPERTY', 'BUSINESS')")
    op.execute("CREATE TYPE entryunit AS ENUM ('TOLA', 'GRAM', 'TEN_GRAM', 'UNIT')")
    op.execute("CREATE TYPE pricesource AS ENUM ('SEED', 'LIVE_API', 'MANUAL')")
    op.execute("CREATE TYPE messagesender AS ENUM ('USER', 'AI')")
    op.execute(
        "CREATE TYPE auditstatus AS ENUM ('PENDING', 'VERIFIED_COMPLIANT', 'NEEDS_REFINEMENT')"
    )

    op.create_table(
        "gold_price_history",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("price_date", sa.Date(), nullable=False),
        sa.Column("usd_per_oz", sa.Numeric(precision=12, scale=4), nullable=True),
        sa.Column("usd_pkr", sa.Numeric(precision=10, scale=4), nullable=True),
        sa.Column("pkr_per_gram", sa.Numeric(precision=14, scale=4), nullable=False),
        sa.Column(
            "source",
            postgresql.ENUM("SEED", "LIVE_API", "MANUAL", name="pricesource", create_type=False),
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_gold_price_history")),
    )
    op.create_index(
        "ix_gold_price_history_price_date_desc",
        "gold_price_history",
        [sa.text("price_date DESC")],
        unique=True,
        postgresql_using="btree",
    )

    op.create_table(
        "users",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("auth_uid", sa.String(), nullable=False),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("full_name", sa.String(), nullable=True),
        sa.Column(
            "role",
            postgresql.ENUM("USER", "ADMIN", name="userrole", create_type=False),
            server_default="USER",
            nullable=False,
        ),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_users")),
        sa.UniqueConstraint("email", name=op.f("uq_users_email")),
    )
    op.create_index(op.f("ix_users_auth_uid"), "users", ["auth_uid"], unique=True)

    op.create_table(
        "chat_sessions",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_chat_sessions_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_sessions")),
    )
    op.create_index(
        "ix_chat_sessions_user_id_updated_at_desc",
        "chat_sessions",
        ["user_id", sa.text("updated_at DESC")],
        unique=False,
        postgresql_using="btree",
    )

    op.create_table(
        "financial_profiles",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column("monthly_income", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("monthly_expenses", sa.Numeric(precision=12, scale=2), nullable=False),
        sa.Column("dependents", sa.Integer(), nullable=False),
        sa.Column("existing_savings", sa.Numeric(precision=14, scale=2), nullable=False),
        sa.Column(
            "risk_tolerance",
            postgresql.ENUM(
                "CONSERVATIVE",
                "MODERATE",
                "GROWTH",
                name="risktolerance",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "horizon",
            postgresql.ENUM(
                "SHORT_TERM",
                "MEDIUM_TERM",
                "LONG_TERM",
                name="horizon",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("updated_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "dependents >= 0 AND dependents <= 20",
            name=op.f("ck_financial_profiles_dependents_range"),
        ),
        sa.CheckConstraint(
            "existing_savings >= 0 AND existing_savings <= 10000000000",
            name=op.f("ck_financial_profiles_existing_savings_range"),
        ),
        sa.CheckConstraint(
            "monthly_expenses >= 0 AND monthly_expenses <= 100000000",
            name=op.f("ck_financial_profiles_monthly_expenses_range"),
        ),
        sa.CheckConstraint(
            "monthly_income > 0 AND monthly_income <= 100000000",
            name=op.f("ck_financial_profiles_monthly_income_range"),
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_financial_profiles_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_financial_profiles")),
        sa.UniqueConstraint("user_id", name=op.f("uq_financial_profiles_user_id")),
    )

    op.create_table(
        "portfolio_holdings",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("user_id", sa.UUID(), nullable=False),
        sa.Column(
            "asset_class",
            postgresql.ENUM(
                "GOLD",
                "STOCK",
                "PROPERTY",
                "BUSINESS",
                name="assetclass",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("asset_symbol", sa.String(), nullable=True),
        sa.Column("asset_name", sa.String(), nullable=True),
        sa.Column("quantity", sa.Numeric(precision=18, scale=8), nullable=False),
        sa.Column("buy_price_pkr", sa.Numeric(precision=18, scale=8), nullable=False),
        sa.Column("entered_quantity", sa.Numeric(precision=18, scale=8), nullable=False),
        sa.Column("entered_price_pkr", sa.Numeric(precision=18, scale=8), nullable=False),
        sa.Column(
            "entered_unit",
            postgresql.ENUM(
                "TOLA", "GRAM", "TEN_GRAM", "UNIT", name="entryunit", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("purchase_date", sa.Date(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "buy_price_pkr > 0", name=op.f("ck_portfolio_holdings_buy_price_positive")
        ),
        sa.CheckConstraint(
            "entered_price_pkr > 0",
            name=op.f("ck_portfolio_holdings_entered_price_positive"),
        ),
        sa.CheckConstraint(
            "entered_quantity > 0",
            name=op.f("ck_portfolio_holdings_entered_quantity_positive"),
        ),
        sa.CheckConstraint("quantity > 0", name=op.f("ck_portfolio_holdings_quantity_positive")),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name=op.f("fk_portfolio_holdings_user_id_users"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_portfolio_holdings")),
    )
    op.create_index(
        "ix_portfolio_holdings_user_id", "portfolio_holdings", ["user_id"], unique=False
    )

    op.create_table(
        "chat_messages",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("session_id", sa.UUID(), nullable=False),
        sa.Column(
            "sender",
            postgresql.ENUM("USER", "AI", name="messagesender", create_type=False),
            nullable=False,
        ),
        sa.Column("content", sa.Text(), nullable=False),
        sa.Column("retrieved_sources", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("guard_flags", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("llm_model", sa.String(), nullable=True),
        sa.Column("latency_ms", sa.Integer(), nullable=True),
        sa.Column("feedback_rating", sa.SmallInteger(), nullable=True),
        sa.Column(
            "audit_status",
            postgresql.ENUM(
                "PENDING",
                "VERIFIED_COMPLIANT",
                "NEEDS_REFINEMENT",
                name="auditstatus",
                create_type=False,
            ),
            server_default="PENDING",
            nullable=False,
        ),
        sa.Column("reviewer_notes", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            "feedback_rating IN (-1, 1)",
            name=op.f("ck_chat_messages_feedback_rating_values"),
        ),
        sa.ForeignKeyConstraint(
            ["session_id"],
            ["chat_sessions.id"],
            name=op.f("fk_chat_messages_session_id_chat_sessions"),
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_chat_messages")),
    )
    op.create_index(
        "ix_chat_messages_audit_status", "chat_messages", ["audit_status"], unique=False
    )
    op.create_index("ix_chat_messages_session_id", "chat_messages", ["session_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_chat_messages_session_id", table_name="chat_messages")
    op.drop_index("ix_chat_messages_audit_status", table_name="chat_messages")
    op.drop_table("chat_messages")

    op.drop_index("ix_portfolio_holdings_user_id", table_name="portfolio_holdings")
    op.drop_table("portfolio_holdings")

    op.drop_table("financial_profiles")

    op.drop_index(
        "ix_chat_sessions_user_id_updated_at_desc",
        table_name="chat_sessions",
    )
    op.drop_table("chat_sessions")

    op.drop_index(op.f("ix_users_auth_uid"), table_name="users")
    op.drop_table("users")

    op.drop_index(
        "ix_gold_price_history_price_date_desc",
        table_name="gold_price_history",
    )
    op.drop_table("gold_price_history")

    op.execute("DROP TYPE IF EXISTS auditstatus")
    op.execute("DROP TYPE IF EXISTS messagesender")
    op.execute("DROP TYPE IF EXISTS pricesource")
    op.execute("DROP TYPE IF EXISTS entryunit")
    op.execute("DROP TYPE IF EXISTS assetclass")
    op.execute("DROP TYPE IF EXISTS horizon")
    op.execute("DROP TYPE IF EXISTS risktolerance")
    op.execute("DROP TYPE IF EXISTS userrole")
