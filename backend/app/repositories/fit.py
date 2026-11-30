"""AI fit scores."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import JobScore


def scores(db: Session, user_id: uuid.UUID, job_ids: list[int]):
    return db.scalars(select(JobScore).where(JobScore.user_id == user_id, JobScore.job_id.in_(job_ids)))
