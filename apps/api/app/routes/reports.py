from uuid import UUID

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.limits import limit
from app.deps import ConfirmedUser, Db, can_manage
from app.models import Challenge, Message, ProjectFile, Proposal, Report, User
from app.notify import notify
from app.routes.challenges import public
from app.routes.projects import entered
from app.schemas import ReportIn

router = APIRouter(prefix="/reports", tags=["reports"])


def reported(db: Session, user: User, body: ReportIn) -> tuple[Challenge, UUID, str]:
    """The challenge it belongs to, its author and a copy of it. People can only report what they can see."""
    if body.target_type == "challenge":
        challenge = public(db, body.target_id)
        parts = (challenge.title, challenge.problem_statement, challenge.context, challenge.constraints,
                 challenge.expected_outcome)
        # Everyone at a company answers for its challenges, so nobody there can report them.
        author = user.id if can_manage(db, user, challenge.organization_id) else challenge.created_by
        return challenge, author, "\n\n".join(parts)
    if body.target_type == "proposal":
        proposal = db.get(Proposal, body.target_id)
        if proposal and can_manage(db, user, proposal.challenge.organization_id):
            text = "\n\n".join(filter(None, (proposal.title, proposal.approach, proposal.assumptions)))
            return proposal.challenge, proposal.contributor_id, text
    elif body.target_type == "message":
        message = db.get(Message, body.target_id)
        if message:
            project, _ = entered(db, user, message.project_id)
            return project.challenge, message.sender_id, message.body
    else:
        file = db.get(ProjectFile, body.target_id)
        if file:
            project, _ = entered(db, user, file.project_id)
            return project.challenge, file.uploaded_by, file.name
    raise HTTPException(404, "This is no longer here.")


@router.post("", status_code=204)
def report(body: ReportIn, user: ConfirmedUser, db: Db) -> None:
    limit(f"report:{user.id}", 20, 3600)
    challenge, author_id, content = reported(db, user, body)
    if author_id == user.id:
        raise HTTPException(403, "You can't report your own content.")
    if body.reason == "other" and not body.details:
        raise HTTPException(422, "Tell us what is wrong.")
    new = Report(**body.model_dump(), reporter_id=user.id, challenge_id=challenge.id, author_id=author_id,
                 content=content)
    db.add(new)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "You already reported this. An administrator will look at it.") from exc
    admins = db.scalars(select(User.id).where(User.role == "admin", User.status == "active"))
    notify(db, admins, "report_received", new.id, title=challenge.title, name=user.full_name)
    db.commit()
