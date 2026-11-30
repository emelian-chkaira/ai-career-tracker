"""The user's pipeline: which job is at which stage."""
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session, selectinload

from app.models import Job, UserJob


def entries(db: Session, user_id: uuid.UUID):
    """(UserJob, Job) pairs with company and skills loaded, the most recently touched first."""
    return db.execute(select(UserJob, Job).join(Job, Job.id == UserJob.job_id).where(UserJob.user_id == user_id)
                      .options(selectinload(Job.company), selectinload(Job.skills)).order_by(UserJob.updated_at.desc())).all()


def get(db: Session, user_id: uuid.UUID, job_id: int) -> UserJob | None:
    return db.get(UserJob, (user_id, job_id))


def remove(db: Session, user_id: uuid.UUID, job_id: int) -> None:
    db.execute(delete(UserJob).where(UserJob.user_id == user_id, UserJob.job_id == job_id))
