"""The crawler's task queue, as the operator sees it."""

from sqlalchemy import func, select, text
from sqlalchemy.orm import Session

from app.models import Task


def latest(db: Session, limit: int = 30) -> list[Task]:
    return list(db.scalars(select(Task).order_by(Task.id.desc()).limit(limit)))


def remove_finished(db: Session) -> int:
    return db.execute(text("DELETE FROM tasks WHERE status IN ('done', 'failed')")).rowcount


def pending(db: Session, kind: str) -> Task | None:
    """The newest task of this kind that is queued, running or paused."""
    return db.scalar(
        select(Task).where(Task.kind == kind, Task.status.in_(("queued", "running", "paused"))).order_by(Task.id.desc())
    )


def working(db: Session, ids: list[int]) -> list[Task]:
    """Of these tasks, the ones still running or paused."""
    return list(
        db.scalars(select(Task).where(Task.id.in_(ids), Task.status.in_(("running", "paused"))).order_by(Task.id))
    )


def queued(db: Session):
    return db.scalars(select(Task).where(Task.status == "queued").order_by(Task.id))


def lock_claims(db: Session) -> None:
    """One claim at a time across all workers; the lock ends with the transaction."""
    db.execute(text("SELECT pg_advisory_xact_lock(hashtext('careers:claim'))"))


def queued_kinds(db: Session):
    return db.execute(select(Task.id, Task.kind).where(Task.status == "queued").order_by(Task.id)).all()


def mark_running(db: Session, task_id: int) -> bool:
    """False when the task is no longer queued."""
    return bool(
        db.execute(
            text("UPDATE tasks SET status='running', started_at=now() WHERE id = :i AND status='queued' RETURNING id"),
            {"i": task_id},
        ).first()
    )


def last_created(db: Session, kind: str):
    return db.scalar(select(func.max(Task.created_at)).where(Task.kind == kind))


def fail_stopped_worker_task(db: Session, task_id: int) -> None:
    db.execute(
        text(
            "UPDATE tasks SET status='failed', error='interrupted: the worker was stopped', finished_at=now() "
            "WHERE id=:i AND status IN ('running','paused')"
        ),
        {"i": task_id},
    )


def fail_interrupted_by_restart(db: Session) -> None:
    """Mail syncs and AI scoring run in threads of the API process: after a restart any "running" one is dead."""
    db.execute(
        text(
            "UPDATE tasks SET status='failed', error='interrupted by a server restart: press Sync now again' "
            "WHERE kind IN ('mail_sync','fit_score') AND status='running'"
        )
    )
