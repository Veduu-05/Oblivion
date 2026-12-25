"""In-app notifications. They join the caller's transaction, so nobody hears about something that was rolled back."""

from collections.abc import Iterable
from typing import Any
from uuid import UUID

from sqlalchemy import delete, func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.models import Notification, OrganizationMember


def company_people(db: Session, organization_id: UUID) -> set[UUID]:
    return set(db.scalars(select(OrganizationMember.user_id).where(
        OrganizationMember.organization_id == organization_id, OrganizationMember.status == "active")))


def notify(db: Session, people: Iterable[UUID], kind: str, target_id: UUID, **payload: Any) -> None:
    db.add_all(Notification(user_id=person, type=kind, target_id=target_id, payload=payload) for person in people)


def notify_counted(
    db: Session, kind: str, people: Iterable[UUID], project_id: UUID, title: str, sender: str,
) -> None:
    """One notification per workspace, which counts new messages (or files) until it is read."""
    for person in people:
        new = insert(Notification).values(user_id=person, type=kind, target_id=project_id,
                                          payload={"title": title, "name": sender, "count": 1})
        count = func.jsonb_build_object("count", Notification.payload["count"].as_integer() + 1)
        db.execute(new.on_conflict_do_update(
            index_elements=[Notification.user_id, Notification.type, Notification.target_id],
            index_where=text("type IN ('message', 'file') AND read_at IS NULL"),
            set_={"payload": new.excluded.payload.op("||")(count), "created_at": func.clock_timestamp()}))


def forget(db: Session, kind: str, target_id: UUID, person: UUID | None = None) -> None:
    """Remove unread notifications about something that no longer holds."""
    query = delete(Notification).where(
        Notification.type == kind, Notification.target_id == target_id, Notification.read_at.is_(None))
    db.execute(query.where(Notification.user_id == person) if person else query)
