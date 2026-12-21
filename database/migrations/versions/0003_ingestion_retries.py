"""Add retry leases and failure-attempt history to ingestion batches."""

from alembic import op
import sqlalchemy as sa

revision = "0003_ingestion_retries"
down_revision = "0002_ingestion_metadata"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column(
        "ingestion_batches",
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
    )
    op.add_column("ingestion_batches", sa.Column("lease_token", sa.String(length=36), nullable=True))
    op.add_column(
        "ingestion_batches", sa.Column("lease_expires_at", sa.DateTime(timezone=True), nullable=True)
    )
    op.add_column("ingestion_batches", sa.Column("attempt_history", sa.JSON(), nullable=True))


def downgrade() -> None:
    op.drop_column("ingestion_batches", "attempt_history")
    op.drop_column("ingestion_batches", "lease_expires_at")
    op.drop_column("ingestion_batches", "lease_token")
    op.drop_column("ingestion_batches", "attempt_count")
