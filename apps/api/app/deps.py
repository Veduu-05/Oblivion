"""Who is asking, and what they may see."""

from typing import Annotated, Any
from uuid import UUID

from fastapi import Cookie, Depends, HTTPException, Request
from sqlalchemy import ColumnElement, and_, select
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.db import get_db
from app.core.security import session_user
from app.models import AuditLog, Bookmark, Challenge, Organization, OrganizationMember, User
from app.schemas import ChallengeOut

Db = Annotated[Session, Depends(get_db)]


def visitor(request: Request) -> str:
    """The visitor's address. CLIENT_IP_HEADER may only name a header that the host always sets itself."""
    named = request.headers.get(settings.client_ip_header) if settings.client_ip_header else None
    return named or (request.client.host if request.client else "unknown")


def maybe_user(db: Db, session: Annotated[str | None, Cookie()] = None) -> User | None:
    return session_user(db, session) if session else None


MaybeUser = Annotated[User | None, Depends(maybe_user)]


def signed_in(user: MaybeUser) -> User:
    if not user:
        raise HTTPException(401, "Sign in first.")
    return user


CurrentUser = Annotated[User, Depends(signed_in)]


def confirmed(user: CurrentUser) -> User:
    if not user.email_verified_at:
        raise HTTPException(403, "Confirm your email address first.")
    return user


ConfirmedUser = Annotated[User, Depends(confirmed)]


def admin(user: CurrentUser) -> User:
    if user.role != "admin":
        raise HTTPException(403, "Administrators only.")
    return user


AdminUser = Annotated[User, Depends(admin)]


def organization_of(db: Session, user: User) -> Organization | None:
    return db.scalar(
        select(Organization).join(OrganizationMember)
        .where(OrganizationMember.user_id == user.id, OrganizationMember.status == "active")
    )


def is_public() -> ColumnElement[bool]:
    # A company whose people are all suspended disappears until one of them is back.
    staffed = (select(OrganizationMember.id).join(User, User.id == OrganizationMember.user_id)
               .where(OrganizationMember.organization_id == Organization.id, OrganizationMember.status == "active",
                      User.status == "active").exists())
    return and_(
        Challenge.status.in_(("published", "in_review", "resolved")),
        Challenge.visibility == "public",
        Challenge.organization.has(and_(Organization.verification_status == "verified", staffed)),
    )


def can_manage(db: Session, user: User | None, organization_id: UUID) -> bool:
    organization = organization_of(db, user) if user else None
    return organization is not None and organization.id == organization_id


def present(db: Session, challenges: list[Challenge], user: User | None) -> list[ChallengeOut]:
    saved = set(db.scalars(select(Bookmark.challenge_id).where(
        Bookmark.user_id == user.id, Bookmark.challenge_id.in_([c.id for c in challenges])
    ))) if user else set()
    return [ChallengeOut.model_validate(c).model_copy(update={"saved": c.id in saved}) for c in challenges]


def audit(db: Session, actor: User, action: str, target: Any, **details: str) -> None:
    db.add(AuditLog(actor_id=actor.id, action=action, target_type=target.__tablename__, target_id=target.id,
                    details=details))
