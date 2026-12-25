"""In-app notifications."""

from alembic import op

revision = "0004"
down_revision = "0003"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE notifications (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  type VARCHAR(40) NOT NULL,
  -- The project, proposal, company or challenge it is about, depending on the type.
  target_id UUID NOT NULL,
  payload JSONB NOT NULL DEFAULT '{}',
  read_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX idx_notifications_user ON notifications(user_id, created_at DESC);
CREATE INDEX idx_notifications_unread ON notifications(user_id) WHERE read_at IS NULL;
-- Unread messages of one workspace share one notification that counts them.
CREATE UNIQUE INDEX uq_unread_messages ON notifications(user_id, target_id) WHERE type = 'message' AND read_at IS NULL;
""")


def downgrade() -> None:
    op.execute("DROP TABLE notifications")
