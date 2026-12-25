"""Files shared in a workspace."""

from alembic import op

revision = "0005"
down_revision = "0004"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
CREATE TABLE project_files (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  project_id UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
  uploaded_by UUID NOT NULL REFERENCES users(id),
  name VARCHAR(150) NOT NULL,
  mime_type VARCHAR(100) NOT NULL,
  size_bytes INTEGER NOT NULL CHECK (size_bytes > 0),
  content BYTEA NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT clock_timestamp()
);
CREATE INDEX idx_project_files_project ON project_files(project_id, created_at DESC);

-- New files are counted in one alert per workspace, like messages.
DROP INDEX uq_unread_messages;
CREATE UNIQUE INDEX uq_unread_counted ON notifications(user_id, type, target_id)
  WHERE type IN ('message', 'file') AND read_at IS NULL;
""")


def downgrade() -> None:
    op.execute("""
DROP TABLE project_files;
DELETE FROM notifications WHERE type = 'file';
DROP INDEX uq_unread_counted;
CREATE UNIQUE INDEX uq_unread_messages ON notifications(user_id, target_id) WHERE type = 'message' AND read_at IS NULL;
""")
