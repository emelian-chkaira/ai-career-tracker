"""Saved searches (alerts). Following an employer is a saved search with `follow_company` in its parameters."""

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import SavedSearch


def for_user(db: Session, user_id: uuid.UUID, newest_first: bool = False):
    q = select(SavedSearch).where(SavedSearch.user_id == user_id)
    return db.scalars(q.order_by(SavedSearch.id.desc()) if newest_first else q)


def count(db: Session, user_id: uuid.UUID) -> int:
    return db.scalar(select(func.count()).select_from(SavedSearch).where(SavedSearch.user_id == user_id))


def owned(db: Session, user_id: uuid.UUID, search_id: int) -> SavedSearch | None:
    s = db.get(SavedSearch, search_id)
    return s if s and s.user_id == user_id else None


def follows(db: Session, user_id: uuid.UUID):
    return db.scalars(
        select(SavedSearch).where(
            SavedSearch.user_id == user_id, SavedSearch.params["follow_company"].astext.is_not(None)
        )
    )


def with_alerts(db: Session):
    return db.scalars(select(SavedSearch).where(SavedSearch.alert_frequency != "off"))


def everyones(db: Session):
    return db.scalars(select(SavedSearch))
