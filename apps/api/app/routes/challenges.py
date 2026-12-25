from datetime import UTC, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query, Request
from sqlalchemy import Text, cast, func, or_, select
from sqlalchemy.dialects.postgresql import TSQUERY, insert
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.ai import categorize
from app.ai.index import embed_question, index
from app.core.config import settings
from app.core.limits import limit
from app.deps import (
    ConfirmedUser,
    CurrentUser,
    Db,
    MaybeUser,
    audit,
    can_manage,
    is_public,
    organization_of,
    present,
    visitor,
)
from app.models import Bookmark, Challenge, DocumentChunk, Organization, Proposal, User
from app.notify import company_people, notify
from app.routes.organizations import slugify
from app.schemas import (
    AnswerOut,
    Category,
    ChallengeIn,
    ChallengeOut,
    ChallengePage,
    ChallengeStatusIn,
    Difficulty,
    Industry,
    ProposalIn,
    ProposalOut,
    QuestionIn,
    SuggestIn,
    SuggestOut,
)

router = APIRouter(prefix="/challenges", tags=["challenges"])

# Set with evals/retrieval.py: passages further from the search than this are about something else.
FAR = 0.40

# Archived is final for the company, so a takedown by an administrator sticks.
NEXT = {
    "draft": {"published", "archived"},
    "published": {"paused", "in_review", "resolved", "archived"},
    "paused": {"published", "archived"},
    "in_review": {"published", "resolved", "archived"},
    "resolved": {"archived"},
    "archived": set[str](),
}


def managed(db: Session, user: User, challenge_id: UUID) -> Challenge:
    """The locked challenge, if the user's company owns it. Otherwise it looks like it does not exist."""
    challenge = db.get(Challenge, challenge_id, with_for_update={"of": Challenge})
    if not challenge or not can_manage(db, user, challenge.organization_id):
        raise HTTPException(404, "Challenge not found.")
    return challenge


def take_down(db: Session, admin: User, challenge: Challenge) -> None:
    """Close a locked challenge for good. The caller commits."""
    audit(db, admin, "challenge.taken_down", challenge, previous=challenge.status)
    if challenge.status != "archived":
        notify(db, company_people(db, challenge.organization_id), "challenge_taken_down", challenge.id,
               title=challenge.title)
    challenge.status = "archived"


def public(db: Session, challenge_id: UUID) -> Challenge:
    challenge = db.scalar(select(Challenge).where(Challenge.id == challenge_id, is_public()))
    if not challenge:
        raise HTTPException(404, "Challenge not found.")
    return challenge


@router.get("")
def list_challenges(
    request: Request, db: Db, user: MaybeUser,
    q: Annotated[str, Query(max_length=200)] = "",
    industry: Industry | None = None, category: Category | None = None, difficulty: Difficulty | None = None,
    status: Annotated[str | None, Query(pattern="^(published|in_review|resolved)$")] = None,
    saved: bool = False,
    page: Annotated[int, Query(ge=1, le=1000)] = 1, size: Annotated[int, Query(ge=1, le=50)] = 20,
) -> ChallengePage:
    query = select(Challenge).where(is_public())
    for column, value in ((Challenge.industry, industry), (Challenge.category, category),
                          (Challenge.difficulty, difficulty), (Challenge.status, status)):
        if value:
            query = query.where(column == value)
    if saved:
        if not user:
            raise HTTPException(401, "Sign in to see saved challenges.")
        query = query.where(Challenge.id.in_(select(Bookmark.challenge_id).where(Bookmark.user_id == user.id)))
    if q.strip():
        if settings.client_ip_header:  # Without it everyone would share one limit: pages search from the web server.
            limit(f"search:{visitor(request)}", 60, 60)
        # plainto_tsquery needs every word; matching any word and ranking by weight suits plain questions better.
        words = cast(func.replace(cast(func.plainto_tsquery("english", q), Text), "&", "|"), TSQUERY)
        # shortcut: compares every published passage, add an HNSW index when there are tens of thousands.
        distance = DocumentChunk.embedding.cosine_distance(embed_question(q.strip()))
        nearest = (select(DocumentChunk.challenge_id, func.min(distance).label("distance"))
                   .group_by(DocumentChunk.challenge_id).subquery())
        keyword = Challenge.search.op("@@")(words)
        query = (query.outerjoin(nearest, nearest.c.challenge_id == Challenge.id)
                 # A search made only of words like "the" has nothing to look for.
                 .where(func.numnode(words) > 0, or_(keyword, nearest.c.distance < FAR))
                 .order_by((0.25 * func.ts_rank(Challenge.search, words)
                            - func.coalesce(nearest.c.distance, 1)).desc()))
    total = db.scalar(select(func.count()).select_from(query.order_by(None).subquery())) or 0
    rows = db.scalars(query.order_by(Challenge.published_at.desc(), Challenge.id).limit(size).offset((page - 1) * size))
    return ChallengePage(items=present(db, list(rows), user), total=total)


@router.post("/suggest-category")
def suggest_category(body: SuggestIn, user: CurrentUser) -> SuggestOut:
    limit(f"suggest:{user.id}", 60, 3600)
    return SuggestOut.model_validate({"category": categorize.suggest(f"{body.title}. {body.problem_statement}")})


@router.get("/{slug}")
def get_challenge(slug: str, db: Db, user: MaybeUser) -> ChallengeOut:
    allowed = is_public()
    organization = organization_of(db, user) if user else None
    if organization:
        allowed = or_(allowed, Challenge.organization_id == organization.id)
    query = select(Challenge).where(Challenge.slug == slug)
    if not user or user.role != "admin":
        query = query.where(allowed)
    challenge = db.scalar(query)
    if not challenge:
        raise HTTPException(404, "Challenge not found.")
    return present(db, [challenge], user)[0]


@router.post("", status_code=201)
def create_challenge(body: ChallengeIn, user: ConfirmedUser, db: Db) -> ChallengeOut:
    limit(f"challenge:{user.id}", 30, 3600)
    organization = organization_of(db, user)
    if not organization:
        raise HTTPException(403, "Register a company before posting a challenge.")
    challenge = Challenge(**body.model_dump(), organization_id=organization.id, created_by=user.id,
                          slug=slugify(body.title))
    db.add(challenge)
    db.commit()
    return present(db, [challenge], user)[0]


@router.patch("/{challenge_id}")
def edit_challenge(challenge_id: UUID, body: ChallengeIn, user: ConfirmedUser, db: Db) -> ChallengeOut:
    challenge = managed(db, user, challenge_id)
    if challenge.status in ("resolved", "archived"):
        raise HTTPException(409, "A closed challenge can't be edited.")
    for field, value in body.model_dump().items():
        setattr(challenge, field, value)
    if challenge.published_at:
        index(db, challenge)
    db.commit()
    return present(db, [challenge], user)[0]


@router.post("/{challenge_id}/status")
def change_status(challenge_id: UUID, body: ChallengeStatusIn, user: ConfirmedUser, db: Db) -> ChallengeOut:
    if user.role == "admin" and body.status == "archived":
        taken_down = db.get(Challenge, challenge_id, with_for_update={"of": Challenge})
        if not taken_down:
            raise HTTPException(404, "Challenge not found.")
        challenge = taken_down
        take_down(db, user, challenge)
    else:
        challenge = managed(db, user, challenge_id)
        if body.status not in NEXT[challenge.status]:
            raise HTTPException(409, f"A challenge can't go from {challenge.status} to {body.status}.")
        if body.status == "published":
            organization = db.get_one(Organization, challenge.organization_id, with_for_update=True)
            if organization.verification_status != "verified":
                raise HTTPException(403, "Your company has to be verified before you can publish.")
            challenge.published_at = challenge.published_at or datetime.now(UTC)
            index(db, challenge)
    challenge.status = body.status
    db.commit()
    return present(db, [challenge], user)[0]


@router.put("/{challenge_id}/bookmark", status_code=204)
def save(challenge_id: UUID, user: CurrentUser, db: Db) -> None:
    public(db, challenge_id)
    db.execute(insert(Bookmark).values(user_id=user.id, challenge_id=challenge_id).on_conflict_do_nothing())
    db.commit()


@router.delete("/{challenge_id}/bookmark", status_code=204)
def unsave(challenge_id: UUID, user: CurrentUser, db: Db) -> None:
    bookmark = db.get(Bookmark, (user.id, challenge_id))
    if bookmark:
        db.delete(bookmark)
        db.commit()


@router.post("/{challenge_id}/proposals", status_code=201)
def submit_proposal(challenge_id: UUID, body: ProposalIn, user: ConfirmedUser, db: Db) -> ProposalOut:
    limit(f"proposal:{user.id}", 20, 3600)
    challenge = public(db, challenge_id)
    if challenge.status != "published":
        raise HTTPException(409, "This challenge isn't taking proposals right now.")
    if user.role == "admin" or can_manage(db, user, challenge.organization_id):
        raise HTTPException(403, "You can't answer this challenge from this account.")
    proposal = Proposal(**body.model_dump(), challenge_id=challenge.id, contributor_id=user.id)
    db.add(proposal)
    try:
        db.flush()
        notify(db, company_people(db, challenge.organization_id), "proposal_received", proposal.id,
               title=challenge.title, name=user.full_name)
        db.commit()
    except IntegrityError as exc:
        raise HTTPException(409, "You already sent a proposal for this challenge.") from exc
    db.refresh(proposal)
    return ProposalOut.model_validate(proposal)


@router.post("/{challenge_id}/assistant/query")
def ask(challenge_id: UUID, body: QuestionIn, user: ConfirmedUser, db: Db) -> AnswerOut:
    from app.ai import assistant  # Google's library takes 75 MB, so it loads with the first question.

    # Only public briefs reach the model provider.
    challenge = public(db, challenge_id)
    limit(f"ask:{user.id}", 20, 3600)
    limit(f"ask-daily:{user.id}", 50, 86400)
    return assistant.answer(db, challenge.id, body.question)
