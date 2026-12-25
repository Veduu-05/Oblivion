from datetime import date, datetime
from typing import Any
from uuid import UUID, uuid4

from pgvector.sqlalchemy import Vector
from sqlalchemy import DateTime, FetchedValue, ForeignKey, String, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, TSVECTOR
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    type_annotation_map = {datetime: DateTime(timezone=True), list[str]: ARRAY(String), dict[str, Any]: JSONB}


class User(Base):
    __tablename__ = "users"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    email: Mapped[str]
    password_hash: Mapped[str]
    full_name: Mapped[str]
    skills: Mapped[list[str]] = mapped_column(default=list)
    role: Mapped[str] = mapped_column(default="contributor")
    status: Mapped[str] = mapped_column(default="active")
    suspension_reason: Mapped[str | None]
    adult_confirmed_at: Mapped[datetime | None]
    email_verified_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())


class AuthToken(Base):
    __tablename__ = "auth_tokens"
    token_hash: Mapped[str] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    purpose: Mapped[str]
    expires_at: Mapped[datetime]


class Organization(Base):
    __tablename__ = "organizations"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    name: Mapped[str]
    slug: Mapped[str]
    website: Mapped[str]
    industry: Mapped[str]
    verification_status: Mapped[str] = mapped_column(default="pending")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class OrganizationMember(Base):
    __tablename__ = "organization_members"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    member_role: Mapped[str] = mapped_column(default="member")
    status: Mapped[str] = mapped_column(default="active")


class Challenge(Base):
    __tablename__ = "challenges"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    organization_id: Mapped[UUID] = mapped_column(ForeignKey("organizations.id"))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str]
    slug: Mapped[str]
    problem_statement: Mapped[str]
    context: Mapped[str]
    constraints: Mapped[str]
    expected_outcome: Mapped[str]
    industry: Mapped[str]
    category: Mapped[str]
    skills: Mapped[list[str]] = mapped_column(default=list)
    difficulty: Mapped[str]
    visibility: Mapped[str] = mapped_column(default="public")
    status: Mapped[str] = mapped_column(default="draft")
    published_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    search: Mapped[Any] = mapped_column(TSVECTOR, FetchedValue(), deferred=True)
    organization: Mapped[Organization] = relationship(lazy="joined", innerjoin=True)


class DocumentChunk(Base):
    __tablename__ = "document_chunks"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    challenge_id: Mapped[UUID] = mapped_column(ForeignKey("challenges.id"))
    chunk_index: Mapped[int]
    source_label: Mapped[str]
    content: Mapped[str]
    embedding: Mapped[Any] = mapped_column(Vector(384))
    content_hash: Mapped[str]


class Bookmark(Base):
    __tablename__ = "bookmarks"
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    challenge_id: Mapped[UUID] = mapped_column(ForeignKey("challenges.id"), primary_key=True)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Proposal(Base):
    __tablename__ = "proposals"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    challenge_id: Mapped[UUID] = mapped_column(ForeignKey("challenges.id"))
    contributor_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    title: Mapped[str]
    approach: Mapped[str]
    skills: Mapped[list[str]] = mapped_column(default=list)
    estimated_timeline: Mapped[str]
    assumptions: Mapped[str] = mapped_column(default="")
    status: Mapped[str] = mapped_column(default="submitted")
    organization_feedback: Mapped[str] = mapped_column(default="")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(server_default=func.now(), onupdate=func.now())
    challenge: Mapped[Challenge] = relationship(lazy="joined", innerjoin=True)
    contributor: Mapped[User] = relationship(lazy="joined", innerjoin=True)


class Project(Base):
    """The workspace of a challenge, shared by its company and the contributors it accepted."""
    __tablename__ = "projects"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    challenge_id: Mapped[UUID] = mapped_column(ForeignKey("challenges.id"))
    status: Mapped[str] = mapped_column(default="active")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    challenge: Mapped[Challenge] = relationship(lazy="joined", innerjoin=True)


class ProjectMember(Base):
    __tablename__ = "project_members"
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"), primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"), primary_key=True)
    joined_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Milestone(Base):
    __tablename__ = "milestones"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    title: Mapped[str]
    due_date: Mapped[date | None]
    status: Mapped[str] = mapped_column(default="planned")
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class Message(Base):
    __tablename__ = "messages"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    sender_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    body: Mapped[str]
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
    sender: Mapped[User] = relationship(lazy="joined", innerjoin=True)


class ProjectFile(Base):
    __tablename__ = "project_files"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    project_id: Mapped[UUID] = mapped_column(ForeignKey("projects.id"))
    uploaded_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    name: Mapped[str]
    mime_type: Mapped[str]
    size_bytes: Mapped[int]
    content: Mapped[bytes] = mapped_column(deferred=True)  # loaded for downloads only
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())
    uploader: Mapped[User] = relationship(lazy="joined", innerjoin=True)


class Notification(Base):
    __tablename__ = "notifications"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    type: Mapped[str]
    target_id: Mapped[UUID]
    payload: Mapped[dict[str, Any]] = mapped_column(default=dict)
    read_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.clock_timestamp())


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    reporter_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    target_type: Mapped[str]
    target_id: Mapped[UUID]
    challenge_id: Mapped[UUID] = mapped_column(ForeignKey("challenges.id"))
    author_id: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    content: Mapped[str]
    reason: Mapped[str]
    details: Mapped[str] = mapped_column(default="")
    status: Mapped[str] = mapped_column(default="open")
    reviewed_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    reviewed_at: Mapped[datetime | None]
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())
    challenge: Mapped[Challenge] = relationship(lazy="joined", innerjoin=True)
    reporter: Mapped[User] = relationship(lazy="joined", innerjoin=True, foreign_keys=[reporter_id])
    author: Mapped[User] = relationship(lazy="joined", innerjoin=True, foreign_keys=[author_id])


class AuditLog(Base):
    __tablename__ = "audit_logs"
    id: Mapped[UUID] = mapped_column(primary_key=True, default=uuid4)
    actor_id: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str]
    target_type: Mapped[str]
    target_id: Mapped[UUID]
    details: Mapped[dict[str, Any]] = mapped_column("metadata", default=dict)
