"""What the /tasks endpoints do. No web framework here: routes call these."""

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Task


def task(tid: int, db: Session):
    t = db.get(Task, tid)
    if not t or t.kind != "live_search":
        raise AppError(404)  # only live-search progress is public
    return {"id": t.id, "status": t.status, "progress": t.progress}
