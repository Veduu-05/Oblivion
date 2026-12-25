"""Accounts, organizations, challenges, bookmarks, proposals and the audit log."""

from alembic import op

revision = "0001"
down_revision = None
branch_labels = None
depends_on = None

UPGRADE = """
CREATE TABLE users (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  email VARCHAR(320) NOT NULL UNIQUE CHECK (email = lower(email)),
  password_hash TEXT NOT NULL,
  full_name VARCHAR(120) NOT NULL,
  skills TEXT[] NOT NULL DEFAULT '{}',
  role VARCHAR(20) NOT NULL DEFAULT 'contributor' CHECK (role IN ('contributor','admin')),
  status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active','suspended')),
  email_verified_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

-- Sessions and emailed links. Only a SHA-256 of each token is stored.
CREATE TABLE auth_tokens (
  token_hash CHAR(64) PRIMARY KEY,
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  purpose VARCHAR(20) NOT NULL CHECK (purpose IN ('session','verify_email','reset_password')),
  expires_at TIMESTAMPTZ NOT NULL,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_auth_tokens_user ON auth_tokens(user_id, purpose);

CREATE TABLE organizations (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  name VARCHAR(180) NOT NULL,
  slug VARCHAR(200) NOT NULL UNIQUE,
  website TEXT NOT NULL,
  industry VARCHAR(100) NOT NULL,
  verification_status VARCHAR(20) NOT NULL DEFAULT 'pending'
    CHECK (verification_status IN ('pending','verified','rejected')),
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE TABLE organization_members (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id),
  user_id UUID NOT NULL REFERENCES users(id),
  member_role VARCHAR(20) NOT NULL DEFAULT 'member' CHECK (member_role IN ('owner','admin','member')),
  status VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active','removed')),
  joined_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  UNIQUE (organization_id, user_id)
);
CREATE INDEX idx_members_user ON organization_members(user_id);

-- Generated columns need an immutable expression, and array_to_string is only marked stable.
CREATE FUNCTION challenge_search(title TEXT, skills TEXT[], body TEXT) RETURNS tsvector
LANGUAGE sql IMMUTABLE PARALLEL SAFE AS $$
  SELECT setweight(to_tsvector('english'::regconfig, title || ' ' || array_to_string(skills, ' ')), 'A')
      || setweight(to_tsvector('english'::regconfig, body), 'C')
$$;

CREATE TABLE challenges (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  organization_id UUID NOT NULL REFERENCES organizations(id),
  created_by UUID NOT NULL REFERENCES users(id),
  title VARCHAR(140) NOT NULL,
  slug VARCHAR(180) NOT NULL UNIQUE,
  problem_statement TEXT NOT NULL,
  context TEXT NOT NULL,
  constraints TEXT NOT NULL,
  expected_outcome TEXT NOT NULL,
  industry VARCHAR(100) NOT NULL,
  category VARCHAR(100) NOT NULL,
  skills TEXT[] NOT NULL DEFAULT '{}',
  difficulty VARCHAR(20) NOT NULL CHECK (difficulty IN ('beginner','intermediate','advanced')),
  visibility VARCHAR(20) NOT NULL DEFAULT 'public' CHECK (visibility IN ('public','restricted')),
  status VARCHAR(20) NOT NULL DEFAULT 'draft'
    CHECK (status IN ('draft','published','paused','in_review','resolved','archived')),
  published_at TIMESTAMPTZ,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  search tsvector NOT NULL GENERATED ALWAYS AS (challenge_search(title, skills,
    problem_statement || ' ' || context || ' ' || constraints || ' ' || expected_outcome
    || ' ' || industry || ' ' || category)) STORED
);
CREATE INDEX idx_challenges_discovery ON challenges(status, published_at DESC);
CREATE INDEX idx_challenges_org ON challenges(organization_id);
CREATE INDEX idx_challenges_search ON challenges USING gin(search);

CREATE TABLE bookmarks (
  user_id UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
  challenge_id UUID NOT NULL REFERENCES challenges(id) ON DELETE CASCADE,
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  PRIMARY KEY (user_id, challenge_id)
);

CREATE TABLE proposals (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  challenge_id UUID NOT NULL REFERENCES challenges(id),
  contributor_id UUID NOT NULL REFERENCES users(id),
  title VARCHAR(140) NOT NULL,
  approach TEXT NOT NULL,
  skills TEXT[] NOT NULL DEFAULT '{}',
  estimated_timeline VARCHAR(100) NOT NULL,
  assumptions TEXT NOT NULL DEFAULT '',
  status VARCHAR(20) NOT NULL DEFAULT 'submitted'
    CHECK (status IN ('submitted','under_review','needs_changes','accepted','rejected','withdrawn')),
  organization_feedback TEXT NOT NULL DEFAULT '',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
  updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_proposals_challenge ON proposals(challenge_id, status);
CREATE INDEX idx_proposals_contributor ON proposals(contributor_id);
CREATE UNIQUE INDEX uq_one_live_proposal ON proposals(challenge_id, contributor_id) WHERE status <> 'withdrawn';

CREATE TABLE audit_logs (
  id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
  actor_id UUID REFERENCES users(id) ON DELETE SET NULL,
  action VARCHAR(80) NOT NULL,
  target_type VARCHAR(40) NOT NULL,
  target_id UUID NOT NULL,
  metadata JSONB NOT NULL DEFAULT '{}',
  created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX idx_audit_target ON audit_logs(target_type, target_id);
"""


def upgrade() -> None:
    op.execute(UPGRADE)


def downgrade() -> None:
    op.execute("DROP TABLE audit_logs, proposals, bookmarks, challenges, organization_members, organizations, "
               "auth_tokens, users; DROP FUNCTION challenge_search")
