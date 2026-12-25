"""Reports, reasons for suspensions, and the 18+ confirmation."""

from alembic import op

revision = "0006"
down_revision = "0005"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("""
ALTER TABLE users
  ADD COLUMN suspension_reason TEXT,
  -- Empty for accounts made before sign-up asked.
  ADD COLUMN adult_confirmed_at TIMESTAMPTZ;

CREATE TABLE reports (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  reporter_id UUID NOT NULL REFERENCES users(id),
  target_type VARCHAR(20) NOT NULL CHECK (target_type IN ('challenge','proposal','message','file')),
  -- No foreign key: a report outlives what it is about.
  target_id UUID NOT NULL,
  challenge_id UUID NOT NULL REFERENCES challenges(id),
  author_id UUID NOT NULL REFERENCES users(id),
  -- What the reporter saw, because it can be edited or deleted afterwards.
  content TEXT NOT NULL,
  reason VARCHAR(20) NOT NULL CHECK (reason IN ('spam','abusive','misleading','confidential','other')),
  details TEXT NOT NULL DEFAULT '',
  status VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open','dismissed','resolved','removed')),
  reviewed_by UUID REFERENCES users(id),
  reviewed_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_reports_status ON reports(status, created_at);
CREATE UNIQUE INDEX uq_one_open_report ON reports(reporter_id, target_type, target_id) WHERE status = 'open';
""")


def downgrade() -> None:
    op.execute("""
DROP TABLE reports;
ALTER TABLE users DROP COLUMN suspension_reason, DROP COLUMN adult_confirmed_at;
""")
