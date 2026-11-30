"""Market dashboard: aggregates over open jobs (all SQL, cacheable), plus the trend of each skill."""

from sqlalchemy.orm import Session

from app.repositories import analytics as repo


def overview(db: Session, days: int = 90, category: str = "tech", kind: str | None = None) -> dict:
    out = repo.overview(db, days, category, kind)
    for s in out["skills"]:
        s["trend"] = (s["last_30d"] - s["prev_30d"]) / s["prev_30d"] if s["prev_30d"] else None
    return out
