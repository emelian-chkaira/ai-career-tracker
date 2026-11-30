"""The key/value table: settings the operator changes, and the workers' heartbeats and lead."""

import json

from sqlalchemy import or_, select, text
from sqlalchemy.orm import Session

from app.models import KV


def value(db: Session, key: str) -> str | None:
    return db.scalar(select(KV.v).where(KV.k == key))


def delete_key(db: Session, key: str) -> None:
    db.execute(text("DELETE FROM kv WHERE k = :k"), {"k": key})


# ------------------------------------------------------------------ worker heartbeats
def heartbeats(db: Session, prefix: str, old_key: str):
    """Fresh from the database, not from what this session loaded earlier."""
    return db.scalars(
        select(KV).where(or_(KV.k.like(prefix + "%"), KV.k == old_key)).execution_options(populate_existing=True)
    )


def prune_heartbeats(db: Session, prefix: str, old_key: str, older_than: float) -> None:
    db.execute(
        text("DELETE FROM kv WHERE (k LIKE :p OR k = :o) AND (v::json->>'at')::float < :cut"),
        {"p": prefix + "%", "o": old_key, "cut": older_than},
    )


# ------------------------------------------------------------------ the lead: one worker runs the automatic work
def take_lead(db: Session, key: str, worker: str, now: float, stale_before: float) -> bool:
    """Succeeds when nobody leads, this worker already does, or the leader has gone silent."""
    row = db.execute(
        text("""INSERT INTO kv (k, v) VALUES (:k, :v)
        ON CONFLICT (k) DO UPDATE SET v = excluded.v WHERE kv.v::json->>'id' = :id OR (kv.v::json->>'at')::float < :stale RETURNING k"""),
        {"k": key, "v": json.dumps({"id": worker, "at": now}), "id": worker, "stale": stale_before},
    ).first()
    return bool(row)


def release_lead(db: Session, key: str, worker: str) -> None:
    db.execute(text("DELETE FROM kv WHERE k = :k AND v::json->>'id' = :id"), {"k": key, "id": worker})
