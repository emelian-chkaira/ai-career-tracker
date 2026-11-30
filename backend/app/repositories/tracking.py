"""To-dos attached to jobs in the pipeline."""
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Job, JobTask


def job_tasks(db: Session, user_id: uuid.UUID, job_id: int):
    """Open ones first, by due date."""
    return db.scalars(select(JobTask).where(JobTask.user_id == user_id, JobTask.job_id == job_id)
                      .order_by(JobTask.done_at.is_not(None), JobTask.due_at.is_(None), JobTask.due_at, JobTask.id))


def job_task_count(db: Session, user_id: uuid.UUID, job_id: int) -> int:
    return db.scalar(select(func.count()).select_from(JobTask).where(JobTask.user_id == user_id, JobTask.job_id == job_id))


def owned_task(db: Session, user_id: uuid.UUID, task_id: int) -> JobTask | None:
    t = db.get(JobTask, task_id)
    return t if t and t.user_id == user_id else None


def open_tasks(db: Session, user_id: uuid.UUID, limit: int = 100):
    """(JobTask, Job) pairs not done yet."""
    return db.execute(select(JobTask, Job).join(Job, Job.id == JobTask.job_id).where(JobTask.user_id == user_id, JobTask.done_at.is_(None))
                      .order_by(JobTask.due_at.is_(None), JobTask.due_at).limit(limit)).all()
