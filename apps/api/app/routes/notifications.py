from fastapi import APIRouter
from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.deps import CurrentUser, Db
from app.models import Notification, User
from app.schemas import NotificationOut, ReadIn, UnreadOut

router = APIRouter(prefix="/notifications", tags=["notifications"])


def unread(db: Session, user: User) -> int:
    count = select(func.count()).select_from(Notification)
    return db.scalars(count.where(Notification.user_id == user.id, Notification.read_at.is_(None))).one()


@router.get("")
def list_notifications(user: CurrentUser, db: Db) -> list[NotificationOut]:
    # shortcut: the latest 50, add paging and a clean-up of old ones when people get many more.
    rows = db.scalars(select(Notification).where(Notification.user_id == user.id)
                      .order_by(Notification.created_at.desc()).limit(50))
    return [NotificationOut.model_validate(n) for n in rows]


@router.get("/unread")
def count_unread(user: CurrentUser, db: Db) -> UnreadOut:
    return UnreadOut(unread=unread(db, user))


@router.post("/read")
def mark_read(body: ReadIn, user: CurrentUser, db: Db) -> UnreadOut:
    """Everything up to a moment, so what arrives meanwhile stays unread, or the messages and files of one workspace."""
    query = update(Notification).where(Notification.user_id == user.id, Notification.read_at.is_(None))
    if body.up_to:
        query = query.where(Notification.created_at <= body.up_to)
    if body.project_id:
        query = query.where(Notification.type.in_(("message", "file")), Notification.target_id == body.project_id)
    db.execute(query.values(read_at=func.now()))
    db.commit()
    return UnreadOut(unread=unread(db, user))
