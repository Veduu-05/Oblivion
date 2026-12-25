from fastapi import APIRouter
from sqlalchemy import case, func, literal, or_, select
from sqlalchemy.orm import Session

from app.deps import CurrentUser, Db, is_public, organization_of, present
from app.models import Challenge, Proposal, User
from app.routes.notifications import unread
from app.schemas import ChallengeOut, OrganizationOut, ProfileIn, ProposalOut, UserOut

router = APIRouter(prefix="/users/me", tags=["users"])


def describe(db: Session, user: User) -> UserOut:
    organization = organization_of(db, user)
    return UserOut(
        id=user.id, email=user.email, full_name=user.full_name, skills=user.skills,
        role="admin" if user.role == "admin" else "contributor", email_verified=user.email_verified_at is not None,
        organization=OrganizationOut.model_validate(organization) if organization else None,
        unread=unread(db, user),
    )


@router.get("")
def me(user: CurrentUser, db: Db) -> UserOut:
    return describe(db, user)


@router.patch("")
def edit_me(body: ProfileIn, user: CurrentUser, db: Db) -> UserOut:
    user.full_name, user.skills = body.full_name, body.skills
    db.commit()
    return describe(db, user)


@router.get("/proposals")
def my_proposals(user: CurrentUser, db: Db) -> list[ProposalOut]:
    rows = db.scalars(
        select(Proposal).where(Proposal.contributor_id == user.id).order_by(Proposal.created_at.desc()).limit(100))
    return [ProposalOut.model_validate(p) for p in rows]


@router.get("/matches")
def matches(user: CurrentUser, db: Db) -> list[ChallengeOut]:
    """Open challenges that list at least one of the user's skills, most shared skills first."""
    if not user.skills:
        return []
    listed = func.lower(func.array_to_string(Challenge.skills, "\n"))
    has = [(literal("\n") + listed + "\n").contains(f"\n{s.lower()}\n", autoescape=True) for s in user.skills]
    shared = sum((case((h, 1), else_=0) for h in has[1:]), case((has[0], 1), else_=0))
    answered = select(Proposal.challenge_id).where(
        Proposal.contributor_id == user.id, Proposal.status != "withdrawn")
    rows = db.scalars(
        select(Challenge)
        .where(is_public(), Challenge.status == "published", or_(*has), Challenge.id.not_in(answered))
        .order_by(shared.desc(), Challenge.published_at.desc()).limit(10)
    )
    return present(db, list(rows), user)
