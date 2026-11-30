"""Accounts, their signed-in sessions, and everything stored about one of them."""
import datetime as dt
import uuid

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models import RefreshToken, User


def any_exists(db: Session) -> bool:
    return db.scalar(select(User.id).limit(1)) is not None


def newest(db: Session, limit: int = 200):
    return db.scalars(select(User).order_by(User.created_at.desc()).limit(limit))


def delete_user(db: Session, user_id: uuid.UUID) -> None:
    db.execute(delete(User).where(User.id == user_id))          # every user-owned table cascades


def owned_rows(db: Session, model, user_id: uuid.UUID):
    """All rows of a user-owned table (for the data export)."""
    return db.scalars(select(model).where(model.user_id == user_id)).all()


def active_tokens(db: Session, user_id: uuid.UUID):
    now = dt.datetime.now(dt.timezone.utc)
    return db.scalars(select(RefreshToken).where(RefreshToken.user_id == user_id, RefreshToken.revoked.is_(False), RefreshToken.expires_at > now)
                      .order_by(RefreshToken.created_at))


def revoke_tokens(db: Session, user_id: uuid.UUID, family: str | None = None) -> None:
    """One signed-in device (a token family), or all of them."""
    where = [RefreshToken.user_id == user_id]
    if family is not None:
        where.append(RefreshToken.family == family)
    db.execute(update(RefreshToken).where(*where).values(revoked=True))
