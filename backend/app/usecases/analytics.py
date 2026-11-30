"""What the /analytics endpoints do. No web framework here: routes call these."""

import time

from sqlalchemy.orm import Session

from app.services import analytics_service

_cache: dict = {}


def overview(days: int = 90, category: str = "tech", kind: str | None = None, *, db: Session):
    key = (days, category, kind)
    hit = _cache.get(key)
    if hit and time.time() - hit[0] < 300:
        return hit[1]
    data = analytics_service.overview(db, days, category or None, kind)
    _cache[key] = (time.time(), data)
    return data
