"""add_admin_ingestion_tables

Revision ID: a1b2c3d4e5f6
Revises: 986db78efa43
Create Date: 2026-12-30 10:00:00.000000

"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "a1b2c3d4e5f6"
down_revision: str | Sequence[str] | None = "986db78efa43"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute(
        "CREATE TYPE sourcetype AS ENUM ('SHARIAH_KB', 'POLICY_DOC', 'CSV_DATASET', 'OTHER')"
    )
    op.execute("CREATE TYPE ingestionmode AS ENUM ('REPLACE', 'MERGE')")
    op.execute(
        "CREATE TYPE documentstatus AS ENUM "
        "('STAGED', 'ACTIVE', 'SUPERSEDED', 'ROLLED_BACK', 'FAILED')"
    )
    op.execute(
        "CREATE TYPE ingestionaction AS ENUM "
        "('STAGE', 'VALIDATE', 'COMMIT_REPLACE', 'COMMIT_MERGE', 'ROLLBACK', 'DELETE_STAGED')"
    )
    op.execute("CREATE TYPE ingestionlogstatus AS ENUM ('SUCCESS', 'ERROR')")

    op.create_table(
        "admin_documents",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("title", sa.String(length=500), nullable=False),
        sa.Column(
            "source_type",
            postgresql.ENUM(
                "SHARIAH_KB",
                "POLICY_DOC",
                "CSV_DATASET",
                "OTHER",
                name="sourcetype",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("filename", sa.String(length=255), nullable=False),
        sa.Column("content_type", sa.String(length=100), nullable=False),
        sa.Column("file_hash", sa.String(length=64), nullable=False),
        sa.Column(
            "ingestion_mode",
            postgresql.ENUM("REPLACE", "MERGE", name="ingestionmode", create_type=False),
            nullable=True,
        ),
        sa.Column("version_number", sa.Integer(), nullable=False),
        sa.Column("is_active", sa.Boolean(), nullable=False),
        sa.Column(
            "status",
            postgresql.ENUM(
                "STAGED",
                "ACTIVE",
                "SUPERSEDED",
                "ROLLED_BACK",
                "FAILED",
                name="documentstatus",
                create_type=False,
            ),
            server_default="STAGED",
            nullable=False,
        ),
        sa.Column("chunk_count", sa.Integer(), nullable=True),
        sa.Column("row_count", sa.Integer(), nullable=True),
        sa.Column("metadata_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("staged_content_path", sa.String(length=500), nullable=True),
        sa.Column("parsed_text", sa.Text(), nullable=True),
        sa.Column("uploaded_by", sa.UUID(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("activated_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(
            ["uploaded_by"],
            ["users.id"],
            name=op.f("fk_admin_documents_uploaded_by_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_admin_documents")),
    )
    op.create_index(
        "ix_admin_documents_source_type", "admin_documents", ["source_type"], unique=False
    )
    op.create_index("ix_admin_documents_status", "admin_documents", ["status"], unique=False)
    op.create_index("ix_admin_documents_is_active", "admin_documents", ["is_active"], unique=False)
    op.create_index("ix_admin_documents_file_hash", "admin_documents", ["file_hash"], unique=False)

    op.create_table(
        "ingestion_logs",
        sa.Column("id", sa.UUID(), nullable=False),
        sa.Column("document_id", sa.UUID(), nullable=True),
        sa.Column(
            "action",
            postgresql.ENUM(
                "STAGE",
                "VALIDATE",
                "COMMIT_REPLACE",
                "COMMIT_MERGE",
                "ROLLBACK",
                "DELETE_STAGED",
                name="ingestionaction",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("actor_user_id", sa.UUID(), nullable=True),
        sa.Column(
            "status",
            postgresql.ENUM("SUCCESS", "ERROR", name="ingestionlogstatus", create_type=False),
            nullable=False,
        ),
        sa.Column("summary_json", postgresql.JSONB(astext_type=sa.Text()), nullable=True),
        sa.Column("error_message", sa.Text(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["document_id"],
            ["admin_documents.id"],
            name=op.f("fk_ingestion_logs_document_id_admin_documents"),
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["actor_user_id"],
            ["users.id"],
            name=op.f("fk_ingestion_logs_actor_user_id_users"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ingestion_logs")),
    )
    op.create_index(
        "ix_ingestion_logs_document_id", "ingestion_logs", ["document_id"], unique=False
    )
    op.create_index("ix_ingestion_logs_created_at", "ingestion_logs", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_ingestion_logs_created_at", table_name="ingestion_logs")
    op.drop_index("ix_ingestion_logs_document_id", table_name="ingestion_logs")
    op.drop_table("ingestion_logs")

    op.drop_index("ix_admin_documents_file_hash", table_name="admin_documents")
    op.drop_index("ix_admin_documents_is_active", table_name="admin_documents")
    op.drop_index("ix_admin_documents_status", table_name="admin_documents")
    op.drop_index("ix_admin_documents_source_type", table_name="admin_documents")
    op.drop_table("admin_documents")

    op.execute("DROP TYPE IF EXISTS ingestionlogstatus")
    op.execute("DROP TYPE IF EXISTS ingestionaction")
    op.execute("DROP TYPE IF EXISTS documentstatus")
    op.execute("DROP TYPE IF EXISTS ingestionmode")
    op.execute("DROP TYPE IF EXISTS sourcetype")
