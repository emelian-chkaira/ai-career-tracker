"""The per-job assistant's conversation."""

import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import JobChatMessage


def messages(db: Session, user_id: uuid.UUID, job_id: int) -> list[JobChatMessage]:
    return list(
        db.scalars(
            select(JobChatMessage)
            .where(JobChatMessage.user_id == user_id, JobChatMessage.job_id == job_id)
            .order_by(JobChatMessage.at, JobChatMessage.id)
        )
    )


def clear(db: Session, user_id: uuid.UUID, job_id: int) -> None:
    db.execute(delete(JobChatMessage).where(JobChatMessage.user_id == user_id, JobChatMessage.job_id == job_id))
