"""The user's pipeline: which job is at which stage."""

import uuid

from sqlalchemy import delete, select, text
from sqlalchemy.orm import Session, selectinload

from app.models import Job, UserJob


def entries(db: Session, user_id: uuid.UUID):
    """(UserJob, Job) pairs with company and skills loaded, the most recently touched first."""
    return db.execute(
        select(UserJob, Job)
        .join(Job, Job.id == UserJob.job_id)
        .where(UserJob.user_id == user_id)
        .options(selectinload(Job.company), selectinload(Job.skills))
        .order_by(UserJob.updated_at.desc())
    ).all()


def get(db: Session, user_id: uuid.UUID, job_id: int) -> UserJob | None:
    return db.get(UserJob, (user_id, job_id))


def remove(db: Session, user_id: uuid.UUID, job_id: int) -> None:
    db.execute(delete(UserJob).where(UserJob.user_id == user_id, UserJob.job_id == job_id))


def all_entries(db: Session, user_id: uuid.UUID):
    return db.scalars(select(UserJob).where(UserJob.user_id == user_id))


def job_ids_in_stages(db: Session, user_id: uuid.UUID, stages) -> set[int]:
    return set(db.scalars(select(UserJob.job_id).where(UserJob.user_id == user_id, UserJob.stage.in_(stages))))


def stages_of(db: Session, user_id: uuid.UUID, job_ids: list[int]) -> dict:
    return {
        r.job_id: r.stage
        for r in db.scalars(select(UserJob).where(UserJob.user_id == user_id, UserJob.job_id.in_(job_ids)))
    }


def jobs_at_company(db: Session, user_id: uuid.UUID, company_id: int):
    """(job id, title) of the user's pipeline jobs at one employer."""
    return db.execute(
        select(Job.id, Job.title)
        .join(UserJob, UserJob.job_id == Job.id)
        .where(UserJob.user_id == user_id, Job.company_id == company_id)
    ).all()


def follow_ups_until(db: Session, user_id: uuid.UUID, until):
    """(UserJob, Job) pairs whose follow-up date has come by `until`, soonest first."""
    return db.execute(
        select(UserJob, Job)
        .join(Job, Job.id == UserJob.job_id)
        .where(UserJob.user_id == user_id, UserJob.follow_up_at.is_not(None), UserJob.follow_up_at <= until)
        .order_by(UserJob.follow_up_at)
    ).all()


def follow_ups_due(db: Session, now):
    """Everyone's, for the reminder run."""
    return db.execute(
        select(UserJob, Job)
        .join(Job, Job.id == UserJob.job_id)
        .where(UserJob.follow_up_at.is_not(None), UserJob.follow_up_at <= now)
    ).all()


# ------------------------------------------------------------------ across all users (housekeeping)
def tracked_job_ids(db: Session) -> set[int]:
    """Jobs somebody has in a pipeline: housekeeping never removes these."""
    return set(db.scalars(select(UserJob.job_id)))


def count_all(db: Session) -> int:
    return db.execute(text("SELECT count(*) FROM user_jobs")).scalar() or 0
