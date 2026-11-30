"""The crawler's task queue, as the operator sees it."""
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Task


def latest(db: Session, limit: int = 30) -> list[Task]:
    return list(db.scalars(select(Task).order_by(Task.id.desc()).limit(limit)))


def remove_finished(db: Session) -> int:
    return db.execute(text("DELETE FROM tasks WHERE status IN ('done', 'failed')")).rowcount
