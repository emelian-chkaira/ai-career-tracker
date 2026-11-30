"""The IND recognised-sponsor register."""

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.models import Sponsor


def empty(db: Session) -> bool:
    return db.scalar(select(Sponsor.id).limit(1)) is None


def clear(db: Session) -> None:
    db.execute(delete(Sponsor))


def by_kvk(db: Session, kvk: str) -> Sponsor | None:
    return db.scalar(select(Sponsor).where(Sponsor.kvk == kvk).limit(1))


def by_name(db: Session, name_norm: str) -> Sponsor | None:
    return db.scalar(select(Sponsor).where(Sponsor.name_norm == name_norm).limit(1))


def by_name_prefix(db: Session, name_norm: str) -> Sponsor | None:
    """A brand against a legal entity: "adyen" finds "adyen n.v."."""
    return db.scalar(select(Sponsor).where(Sponsor.name_norm.like(f"{name_norm} %")).limit(1))


def name_contains(db: Session, part: str, limit: int = 25):
    return db.scalars(select(Sponsor).where(Sponsor.name_norm.like(f"%{part}%")).limit(limit))
