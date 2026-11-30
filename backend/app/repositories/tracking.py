"""To-dos attached to jobs in the pipeline."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Job, JobEvent, JobTask


def job_tasks(db: Session, user_id: uuid.UUID, job_id: int):
    """Open ones first, by due date."""
    return db.scalars(
        select(JobTask)
        .where(JobTask.user_id == user_id, JobTask.job_id == job_id)
        .order_by(JobTask.done_at.is_not(None), JobTask.due_at.is_(None), JobTask.due_at, JobTask.id)
    )


def job_task_count(db: Session, user_id: uuid.UUID, job_id: int) -> int:
    return db.scalar(
        select(func.count()).select_from(JobTask).where(JobTask.user_id == user_id, JobTask.job_id == job_id)
    )


def owned_task(db: Session, user_id: uuid.UUID, task_id: int) -> JobTask | None:
    t = db.get(JobTask, task_id)
    return t if t and t.user_id == user_id else None


def open_tasks(db: Session, user_id: uuid.UUID, limit: int = 100):
    """(JobTask, Job) pairs not done yet."""
    return db.execute(
        select(JobTask, Job)
        .join(Job, Job.id == JobTask.job_id)
        .where(JobTask.user_id == user_id, JobTask.done_at.is_(None))
        .order_by(JobTask.due_at.is_(None), JobTask.due_at)
        .limit(limit)
    ).all()


def open_task_count(db: Session, user_id: uuid.UUID) -> int:
    return (
        db.scalar(
            select(func.count()).select_from(JobTask).where(JobTask.user_id == user_id, JobTask.done_at.is_(None))
        )
        or 0
    )


# ------------------------------------------------------------------ the timeline of an application
def timeline(db: Session, user_id: uuid.UUID, job_id: int):
    return db.scalars(
        select(JobEvent)
        .where(JobEvent.user_id == user_id, JobEvent.job_id == job_id)
        .order_by(JobEvent.at.desc(), JobEvent.id.desc())
    )


def stage_changes(db: Session, user_id: uuid.UUID):
    """All of the user's stage changes, oldest first."""
    return db.scalars(
        select(JobEvent).where(JobEvent.user_id == user_id, JobEvent.kind == "stage").order_by(JobEvent.at)
    )


def job_stage_changes(db: Session, user_id: uuid.UUID, job_id: int):
    """One job's stage changes, newest first."""
    return db.scalars(
        select(JobEvent)
        .where(JobEvent.user_id == user_id, JobEvent.job_id == job_id, JobEvent.kind == "stage")
        .order_by(JobEvent.at.desc(), JobEvent.id.desc())
    )


def recent_notes(db: Session, user_id: uuid.UUID, job_id: int, limit: int = 10):
    """Timeline entries other than stage changes, newest first."""
    return db.scalars(
        select(JobEvent)
        .where(JobEvent.user_id == user_id, JobEvent.job_id == job_id, JobEvent.kind != "stage")
        .order_by(JobEvent.at.desc())
        .limit(limit)
    ).all()
