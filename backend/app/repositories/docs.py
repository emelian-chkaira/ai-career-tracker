"""The CV and cover letter library (contents are encrypted)."""

import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import UserDoc


def of_kind(db: Session, user_id: uuid.UUID, kind: str) -> list[UserDoc]:
    return list(
        db.scalars(select(UserDoc).where(UserDoc.user_id == user_id, UserDoc.kind == kind).order_by(UserDoc.id))
    )


def has_kind(db: Session, user_id: uuid.UUID, kind: str) -> bool:
    return bool(db.scalar(select(UserDoc.id).where(UserDoc.user_id == user_id, UserDoc.kind == kind).limit(1)))
