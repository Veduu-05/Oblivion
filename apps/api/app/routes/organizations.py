import re
from uuid import UUID, uuid4

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.deps import ConfirmedUser, CurrentUser, Db, can_manage, organization_of, present
from app.models import Challenge, Organization, OrganizationMember, Proposal, User
from app.schemas import ChallengeOut, OrganizationIn, OrganizationOut, ProposalOut

router = APIRouter(prefix="/organizations", tags=["organizations"])


def slugify(value: str) -> str:
    """Readable part plus a random tail, so two equal titles never collide."""
    readable = re.sub(r"[^a-z0-9]+", "-", value.lower()).strip("-")[:100].strip("-")
    return f"{readable}-{uuid4().hex[:6]}".lstrip("-")


def create_organization(db: Session, user: User, body: OrganizationIn) -> Organization:
    # Lock the user so two parallel requests cannot create two organizations.
    db.scalar(select(User.id).where(User.id == user.id).with_for_update())
    if organization_of(db, user):
        raise HTTPException(409, "Your account already belongs to a company.")
    if db.scalar(select(Organization.id).where(func.lower(Organization.name) == body.name.lower())):
        raise HTTPException(409, "That company is already registered.")
    organization = Organization(**body.model_dump(), slug=slugify(body.name))
    db.add(organization)
    db.flush()
    db.add(OrganizationMember(organization_id=organization.id, user_id=user.id, member_role="owner"))
    db.flush()
    return organization


def own(db: Session, user: User, organization_id: UUID) -> None:
    if not can_manage(db, user, organization_id):
        raise HTTPException(404, "Company not found.")


@router.post("", status_code=201)
def register_organization(body: OrganizationIn, user: ConfirmedUser, db: Db) -> OrganizationOut:
    organization = create_organization(db, user, body)
    db.commit()
    return OrganizationOut.model_validate(organization)


@router.post("/{organization_id}/verification")
def request_verification(organization_id: UUID, body: OrganizationIn, user: ConfirmedUser, db: Db) -> OrganizationOut:
    """After a rejection, correct the details and join the queue again."""
    own(db, user, organization_id)
    organization = db.get_one(Organization, organization_id, with_for_update=True)
    if organization.verification_status != "rejected":
        raise HTTPException(409, "Only a rejected company can ask again.")
    organization.name, organization.industry, organization.website = body.name, body.industry, body.website
    organization.verification_status = "pending"
    db.commit()
    return OrganizationOut.model_validate(organization)


@router.get("/{organization_id}/challenges")
def organization_challenges(organization_id: UUID, user: CurrentUser, db: Db) -> list[ChallengeOut]:
    own(db, user, organization_id)
    rows = db.scalars(select(Challenge).where(Challenge.organization_id == organization_id)
                      .order_by(Challenge.created_at.desc()).limit(200))
    return present(db, list(rows), user)


@router.get("/{organization_id}/proposals")
def organization_proposals(organization_id: UUID, user: CurrentUser, db: Db) -> list[ProposalOut]:
    own(db, user, organization_id)
    rows = db.scalars(
        select(Proposal).join(Proposal.challenge).join(Proposal.contributor)
        .where(Challenge.organization_id == organization_id, Proposal.status != "withdrawn", User.status == "active")
        .order_by(Proposal.created_at.desc()).limit(200)
    )
    return [ProposalOut.model_validate(p) for p in rows]
