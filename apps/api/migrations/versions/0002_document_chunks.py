"""Passages of each challenge with their embeddings, for semantic search and the assistant."""

from alembic import op

revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE EXTENSION IF NOT EXISTS vector;
-- Visibility is not copied here: every read joins the challenge, so unpublishing takes effect at once.
CREATE TABLE document_chunks (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  challenge_id UUID NOT NULL REFERENCES challenges(id) ON DELETE CASCADE,
  chunk_index INTEGER NOT NULL,
  source_label VARCHAR(255) NOT NULL,
  content TEXT NOT NULL,
  embedding vector(384) NOT NULL,
  content_hash CHAR(64) NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (challenge_id, chunk_index)
)""")


def downgrade() -> None:
    op.execute("DROP TABLE document_chunks; DROP EXTENSION vector")
