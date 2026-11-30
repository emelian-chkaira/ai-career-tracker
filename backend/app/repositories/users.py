"""Accounts, their signed-in sessions, and everything stored about one of them."""

import datetime as dt
import uuid

from sqlalchemy import delete, select, update
from sqlalchemy.orm import Session

from app.models import AuthToken, RefreshToken, User


def any_exists(db: Session) -> bool:
    return db.scalar(select(User.id).limit(1)) is not None


def newest(db: Session, limit: int = 200):
    return db.scalars(select(User).order_by(User.created_at.desc()).limit(limit))


def delete_user(db: Session, user_id: uuid.UUID) -> None:
    db.execute(delete(User).where(User.id == user_id))  # every user-owned table cascades


def owned_rows(db: Session, model, user_id: uuid.UUID):
    """All rows of a user-owned table (for the data export)."""
    return db.scalars(select(model).where(model.user_id == user_id)).all()


def active_tokens(db: Session, user_id: uuid.UUID):
    now = dt.datetime.now(dt.UTC)
    return db.scalars(
        select(RefreshToken)
        .where(RefreshToken.user_id == user_id, RefreshToken.revoked.is_(False), RefreshToken.expires_at > now)
        .order_by(RefreshToken.created_at)
    )


def revoke_tokens(db: Session, user_id: uuid.UUID, family: str | None = None) -> None:
    """One signed-in device (a token family), or all of them."""
    where = [RefreshToken.user_id == user_id]
    if family is not None:
        where.append(RefreshToken.family == family)
    db.execute(update(RefreshToken).where(*where).values(revoked=True))


def by_email(db: Session, email: str) -> User | None:
    return db.scalar(select(User).where(User.email == email))


def by_firebase_uid(db: Session, uid: str) -> User | None:
    return db.scalar(select(User).where(User.firebase_uid == uid))


def admin_exists(db: Session) -> bool:
    return bool(db.scalar(select(User.id).where(User.role == "admin").limit(1)))


def active(db: Session):
    return db.scalars(select(User).where(User.is_active.is_(True)))


# ------------------------------------------------------------------ sign-in sessions and one-time links
def refresh_token(db: Session, token_hash: str) -> RefreshToken | None:
    return db.scalar(select(RefreshToken).where(RefreshToken.token_hash == token_hash))


def revoke_family(db: Session, family: uuid.UUID) -> None:
    db.execute(update(RefreshToken).where(RefreshToken.family == family).values(revoked=True))


def retire_auth_tokens(db: Session, user_id: uuid.UUID, kind: str, at: dt.datetime) -> None:
    """Mark every unused link of this kind as used: only the newest one works."""
    db.execute(
        update(AuthToken)
        .where(AuthToken.user_id == user_id, AuthToken.kind == kind, AuthToken.used_at.is_(None))
        .values(used_at=at)
    )


def auth_token(db: Session, token_hash: str, kind: str) -> AuthToken | None:
    return db.scalar(select(AuthToken).where(AuthToken.token_hash == token_hash, AuthToken.kind == kind))
