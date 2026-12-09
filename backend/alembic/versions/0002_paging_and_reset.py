"""Paging indexes, and the table a password reset token needs.

Revision 0001 created the five tables. This one adds nothing to them: two indexes that make the two
paged lists cheap (documents newest-first per user, conversations last-used-first per user), and one
new table holding an outstanding reset link as the hash of its token.
"""
import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision = "0002_paging_and_reset"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    """Add the two list indexes and the password reset token table."""
    op.create_index("ix_documents_user_created", "documents", ["user_id", "created_at"])
    op.create_index("ix_conversations_user_updated", "conversations", ["user_id", "updated_at"])
    op.create_table(
        "password_reset_tokens",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("user_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("token_hash", sa.Text(), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("token_hash"),
    )


def downgrade() -> None:
    """Drop the reset token table and the two list indexes."""
    op.drop_table("password_reset_tokens")
    op.drop_index("ix_conversations_user_updated", table_name="conversations")
    op.drop_index("ix_documents_user_created", table_name="documents")
