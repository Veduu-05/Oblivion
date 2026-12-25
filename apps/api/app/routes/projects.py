"""Workspaces: one per challenge, for the company and the contributors whose proposals it accepted."""

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import delete, func, or_, select, tuple_
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.core.limits import limit
from app.deps import ConfirmedUser, CurrentUser, Db, can_manage, organization_of
from app.models import Challenge, Message, Milestone, Project, ProjectMember, Proposal, User
from app.notify import company_people, forget, notify_counted
from app.schemas import (
    MessageIn,
    MessageOut,
    MilestoneIn,
    MilestoneOut,
    MilestoneStatusIn,
    ProjectOut,
    ProjectStatusIn,
    ProjectSummary,
)

router = APIRouter(prefix="/projects", tags=["projects"])

MILESTONES = 100


def admit(db: Session, proposal: Proposal) -> UUID:
    """Open the challenge's workspace if needed and let the accepted contributor in. The caller commits."""
    db.execute(insert(Project).values(challenge_id=proposal.challenge_id).on_conflict_do_update(
        index_elements=[Project.challenge_id], set_={"status": "active"}))
    project_id = db.scalars(select(Project.id).where(Project.challenge_id == proposal.challenge_id)).one()
    db.execute(insert(ProjectMember).values(project_id=project_id, user_id=proposal.contributor_id)
               .on_conflict_do_nothing())
    return project_id


def dismiss(db: Session, proposal: Proposal) -> None:
    """Close the workspace to a contributor whose acceptance was undone. Their messages stay. The caller commits."""
    project_id = db.scalars(select(Project.id).where(Project.challenge_id == proposal.challenge_id)).one()
    db.execute(delete(ProjectMember).where(
        ProjectMember.project_id == project_id, ProjectMember.user_id == proposal.contributor_id))
    for kind in ("message", "file", "proposal_accepted"):
        forget(db, kind, project_id, proposal.contributor_id)


def entered(db: Session, user: User, project_id: UUID, lock: bool = False) -> tuple[Project, bool]:
    """The workspace, and whether the user is on the company's side. To outsiders it looks like it does not exist."""
    project = db.get(Project, project_id, with_for_update={"of": Project} if lock else None)
    if project:
        company = can_manage(db, user, project.challenge.organization_id)
        member = select(ProjectMember).where(ProjectMember.project_id == project_id, ProjectMember.user_id == user.id)
        if company or db.scalar(member):
            return project, company
    raise HTTPException(404, "Workspace not found.")


def open_to(db: Session, user: User, project_id: UUID) -> Project:
    """The locked workspace, if the user may write in it."""
    project, _ = entered(db, user, project_id, lock=True)
    if project.status != "active":
        raise HTTPException(409, "This workspace is finished. The company can reopen it.")
    return project


def everyone_else(db: Session, project: Project, user: User) -> set[UUID]:
    members = db.scalars(select(ProjectMember.user_id).where(ProjectMember.project_id == project.id))
    return {*members, *company_people(db, project.challenge.organization_id)} - {user.id}


def show(db: Session, project: Project, company: bool) -> ProjectOut:
    contributors = db.scalars(select(User).join(ProjectMember, ProjectMember.user_id == User.id)
                              .where(ProjectMember.project_id == project.id).order_by(ProjectMember.joined_at))
    milestones = db.scalars(select(Milestone).where(Milestone.project_id == project.id)
                            .order_by(Milestone.due_date.asc().nulls_last(), Milestone.created_at))
    return ProjectOut.model_validate({
        "id": project.id, "status": project.status, "challenge": project.challenge, "is_company": company,
        "organization": project.challenge.organization, "contributors": list(contributors),
        "milestones": list(milestones),
    })


def message_out(message: Message, user: User) -> MessageOut:
    return MessageOut(id=message.id, sender=message.sender.full_name, mine=message.sender_id == user.id,
                      body=message.body, created_at=message.created_at)


@router.get("")
def my_projects(user: CurrentUser, db: Db) -> list[ProjectSummary]:
    organization = organization_of(db, user)
    mine = or_(Project.id.in_(select(ProjectMember.project_id).where(ProjectMember.user_id == user.id)),
               Challenge.organization_id == (organization.id if organization else None))
    latest = (select(Message.created_at).where(Message.project_id == Project.id)
              .order_by(Message.created_at.desc()).limit(1).correlate(Project).scalar_subquery())
    rows = db.execute(select(Project, latest).join(Project.challenge).where(mine)
                      .order_by(func.coalesce(latest, Project.created_at).desc()).limit(100))
    return [ProjectSummary.model_validate({
        "id": p.id, "status": p.status, "challenge": p.challenge, "organization": p.challenge.organization,
        "last_message_at": at}) for p, at in rows]


@router.get("/{project_id}")
def get_project(project_id: UUID, user: CurrentUser, db: Db) -> ProjectOut:
    return show(db, *entered(db, user, project_id))


@router.patch("/{project_id}/status")
def change_status(project_id: UUID, body: ProjectStatusIn, user: ConfirmedUser, db: Db) -> ProjectOut:
    project, company = entered(db, user, project_id, lock=True)
    if not company:
        raise HTTPException(403, "Only the company can finish or reopen a workspace.")
    project.status = body.status
    db.commit()
    return show(db, project, company)


@router.get("/{project_id}/messages")
def list_messages(
    project_id: UUID, user: CurrentUser, db: Db, before: UUID | None = None, after: UUID | None = None,
    size: Annotated[int, Query(ge=1, le=100)] = 50,
) -> list[MessageOut]:
    """Oldest first. The latest ones, or those just before or after a message you already have."""
    entered(db, user, project_id)
    place = tuple_(Message.created_at, Message.id)
    query = select(Message).where(Message.project_id == project_id)
    for cursor in (before, after):
        if cursor:
            mark = db.scalar(select(Message).where(Message.id == cursor, Message.project_id == project_id))
            if not mark:
                raise HTTPException(404, "Message not found.")
            spot = tuple_(mark.created_at, mark.id)
            query = query.where(place > spot if cursor == after else place < spot)
    if after:
        rows = list(db.scalars(query.order_by(Message.created_at, Message.id).limit(size)))
    else:
        rows = list(db.scalars(query.order_by(Message.created_at.desc(), Message.id.desc()).limit(size)))[::-1]
    return [message_out(m, user) for m in rows]


@router.post("/{project_id}/messages", status_code=201)
def send_message(project_id: UUID, body: MessageIn, user: ConfirmedUser, db: Db) -> MessageOut:
    limit(f"message:{user.id}", 100, 600)
    # The lock makes messages appear in the order of their times, so readers asking for "after" never miss one.
    project = open_to(db, user, project_id)
    message = Message(project_id=project.id, sender_id=user.id, body=body.body)
    db.add(message)
    notify_counted(db, "message", everyone_else(db, project, user), project.id, project.challenge.title, user.full_name)
    db.commit()
    db.refresh(message)
    return message_out(message, user)


@router.post("/{project_id}/milestones", status_code=201)
def add_milestone(project_id: UUID, body: MilestoneIn, user: ConfirmedUser, db: Db) -> MilestoneOut:
    project = open_to(db, user, project_id)
    count = select(func.count()).select_from(Milestone).where(Milestone.project_id == project.id)
    if db.scalars(count).one() >= MILESTONES:
        raise HTTPException(409, f"A workspace can have {MILESTONES} milestones. Delete one first.")
    milestone = Milestone(project_id=project.id, **body.model_dump())
    db.add(milestone)
    db.commit()
    return MilestoneOut.model_validate(milestone)


def milestone_in(db: Session, project: Project, milestone_id: UUID) -> Milestone:
    milestone = db.get(Milestone, milestone_id)
    if not milestone or milestone.project_id != project.id:
        raise HTTPException(404, "Milestone not found.")
    return milestone


@router.patch("/{project_id}/milestones/{milestone_id}")
def change_milestone(
    project_id: UUID, milestone_id: UUID, body: MilestoneStatusIn, user: ConfirmedUser, db: Db,
) -> MilestoneOut:
    milestone = milestone_in(db, open_to(db, user, project_id), milestone_id)
    milestone.status = body.status
    db.commit()
    return MilestoneOut.model_validate(milestone)


@router.delete("/{project_id}/milestones/{milestone_id}", status_code=204)
def delete_milestone(project_id: UUID, milestone_id: UUID, user: ConfirmedUser, db: Db) -> None:
    db.delete(milestone_in(db, open_to(db, user, project_id), milestone_id))
    db.commit()
