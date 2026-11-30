"""What the /track endpoints do. No web framework here: routes call these."""

import datetime as dt

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import JobEvent, JobTask, User, UserJob
from app.repositories import pipeline as pipeline_repo
from app.repositories import tracking as repo
from app.schemas.track import EventIn, TaskIn, TaskPatch, TrackIn
from app.services import tracking_service as ts


def _uj(db, user, job_id) -> UserJob:
    uj = pipeline_repo.get(db, user.id, job_id)
    if not uj:
        raise AppError(404, "this job is not in your pipeline yet")
    return uj


def _task(db: Session, user: User, tid: int) -> JobTask:
    t = repo.owned_task(db, user.id, tid)
    if not t:
        raise AppError(404, "task not found")
    return t


def _task_out(t: JobTask) -> dict:
    return {
        "id": t.id,
        "job_id": t.job_id,
        "title": t.title,
        "due_at": t.due_at,
        "done": t.done_at is not None,
        "done_at": t.done_at,
    }


def get_track(job_id: int, db: Session, user: User):
    uj = pipeline_repo.get(db, user.id, job_id)
    return {"track": ts.view(uj) if uj else None, "events": ts.timeline(db, user.id, job_id)}


def patch_track(job_id: int, body: TrackIn, db: Session, user: User):
    uj = _uj(db, user, job_id)
    d = body.model_dump(exclude_unset=True)
    for k in ("notes", "applied_at", "follow_up_note", "contact", "offer_details"):
        if k in d:
            setattr(uj, k, d[k])
    if body.clear_follow_up:
        uj.follow_up_at = None
        uj.follow_up_note = None
    elif body.follow_up_at:
        uj.follow_up_at = body.follow_up_at
        ts.log(db, user.id, job_id, "follow_up", "Follow-up scheduled", uj.follow_up_note, at=body.follow_up_at)
    db.add(uj)
    db.commit()
    return ts.view(uj)


def add_event(job_id: int, body: EventIn, db: Session, user: User):
    if body.kind not in ts.KINDS:
        raise AppError(400, f"kind must be one of {', '.join(ts.KINDS)}")
    _uj(db, user, job_id)
    e = ts.log(db, user.id, job_id, body.kind, body.title, body.body, body.at)
    db.commit()
    return ts.event_out(e)


def del_event(job_id: int, eid: int, db: Session, user: User):
    e = db.get(JobEvent, eid)
    if not e or e.user_id != user.id or e.job_id != job_id:
        raise AppError(404, "event not found")
    if e.kind == "stage":
        raise AppError(400, "stage history cannot be deleted")
    db.delete(e)
    db.commit()


def my_stats(days: int = 30, *, db: Session, user: User):
    return ts.stats(db, user.id, days)


def my_follow_ups(days: int = 14, *, db: Session, user: User):
    return ts.follow_ups(db, user.id, min(max(days, 1), 90))


def list_tasks(job_id: int, db: Session, user: User):
    return [_task_out(t) for t in repo.job_tasks(db, user.id, job_id)]


def add_task(job_id: int, body: TaskIn, db: Session, user: User):
    _uj(db, user, job_id)
    if repo.job_task_count(db, user.id, job_id) >= 50:
        raise AppError(400, "too many tasks on this job")
    t = JobTask(user_id=user.id, job_id=job_id, title=body.title.strip(), due_at=body.due_at)
    db.add(t)
    db.commit()
    return _task_out(t)


def patch_task(tid: int, body: TaskPatch, db: Session, user: User):
    t = _task(db, user, tid)
    d = body.model_dump(exclude_unset=True)
    if "title" in d and d["title"]:
        t.title = d["title"].strip()
    if "due_at" in d:
        t.due_at = d["due_at"]
    if "done" in d:
        t.done_at = dt.datetime.now(dt.UTC) if d["done"] else None
    db.commit()
    return _task_out(t)


def delete_task(tid: int, db: Session, user: User):
    db.delete(_task(db, user, tid))
    db.commit()


def all_tasks(db: Session, user: User):
    return [_task_out(t) | {"job_title": j.title, "company": j.company.name} for t, j in repo.open_tasks(db, user.id)]
