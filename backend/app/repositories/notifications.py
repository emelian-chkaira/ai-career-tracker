"""In-app notifications."""
import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import Notification


def _unread(user_id: uuid.UUID):
    return Notification.user_id == user_id, Notification.read.is_(False)


def latest(db: Session, user_id: uuid.UUID, unread_only: bool, limit: int):
    q = select(Notification).where(Notification.user_id == user_id).order_by(Notification.id.desc()).limit(limit)
    if unread_only:
        q = q.where(Notification.read.is_(False))
    return db.scalars(q)


def unread_count(db: Session, user_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(Notification).where(*_unread(user_id)))


def owned(db: Session, user_id: uuid.UUID, notification_id: int) -> Notification | None:
    n = db.get(Notification, notification_id)
    return n if n and n.user_id == user_id else None


def mark_all_read(db: Session, user_id: uuid.UUID) -> None:
    db.execute(update(Notification).where(*_unread(user_id)).values(read=True))
