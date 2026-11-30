"""In-app notifications."""

import uuid

from sqlalchemy import func, select, update
from sqlalchemy.orm import Session

from app.models import EmailOutbox, Notification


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


def follow_up_sent(db: Session, user_id: uuid.UUID, job_id: int, due: str) -> bool:
    return bool(
        db.scalar(
            select(Notification.id)
            .where(
                Notification.user_id == user_id,
                Notification.kind == "follow_up",
                Notification.data["job_id"].astext == str(job_id),
                Notification.data["due"].astext == due,
            )
            .limit(1)
        )
    )


# ------------------------------------------------------------------ e-mails waiting to be sent
def pending_outbox(db: Session, limit: int):
    return db.scalars(select(EmailOutbox).where(EmailOutbox.status == "pending").order_by(EmailOutbox.id).limit(limit))
