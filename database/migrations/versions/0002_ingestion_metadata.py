"""Add file metadata and idempotency fields to ingestion batches."""

from alembic import op
import sqlalchemy as sa

revision = "0002_ingestion_metadata"
down_revision = "0001_foundation"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ingestion_batches",
        sa.Column("original_file_name", sa.String(length=255), nullable=True),
    )
    op.add_column(
        "ingestion_batches",
        sa.Column("file_format", sa.String(length=16), nullable=True),
    )
    op.add_column(
        "ingestion_batches",
        sa.Column("file_size_bytes", sa.BigInteger(), nullable=True),
    )
    op.add_column(
        "ingestion_batches",
        sa.Column("sha256", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "ingestion_batches",
        sa.Column("idempotency_key", sa.String(length=64), nullable=True),
    )
    op.add_column(
        "ingestion_batches",
        sa.Column("detected_json_format", sa.String(length=24), nullable=True),
    )
    op.add_column(
        "ingestion_batches",
        sa.Column("schema_metadata", sa.JSON(), nullable=True),
    )
    op.create_index(
        "ix_ingestion_batches_status_started",
        "ingestion_batches",
        ["status", "started_at"],
    )
    op.create_index(
        "uq_ingestion_batches_idempotency_key",
        "ingestion_batches",
        ["idempotency_key"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("uq_ingestion_batches_idempotency_key", table_name="ingestion_batches")
    op.drop_index("ix_ingestion_batches_status_started", table_name="ingestion_batches")
    op.drop_column("ingestion_batches", "schema_metadata")
    op.drop_column("ingestion_batches", "detected_json_format")
    op.drop_column("ingestion_batches", "idempotency_key")
    op.drop_column("ingestion_batches", "sha256")
    op.drop_column("ingestion_batches", "file_size_bytes")
    op.drop_column("ingestion_batches", "file_format")
    op.drop_column("ingestion_batches", "original_file_name")
