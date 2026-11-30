"""Application tracking: timeline, follow-ups, contact/offer details and funnel statistics."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.responses import FollowUp, JobTaskOut, OpenTaskOut, StatsOut, TrackEvent, TrackOut, TrackView, doc
from app.schemas.track import EventIn, TaskIn, TaskPatch, TrackIn
from app.usecases import track as uc

router = APIRouter(prefix="/me", tags=["tracking"])


@router.get("/jobs/{job_id}/track", responses=doc(TrackOut))
def get_track(job_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.get_track(job_id=job_id, db=db, user=user)


@router.patch("/jobs/{job_id}/track", responses=doc(TrackView))
def patch_track(job_id: int, body: TrackIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.patch_track(job_id=job_id, body=body, db=db, user=user)


@router.post("/jobs/{job_id}/events", status_code=201, responses=doc(TrackEvent, 201))
def add_event(job_id: int, body: EventIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.add_event(job_id=job_id, body=body, db=db, user=user)


@router.delete("/jobs/{job_id}/events/{eid}", status_code=204)
def del_event(job_id: int, eid: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.del_event(job_id=job_id, eid=eid, db=db, user=user)


@router.get("/stats", responses=doc(StatsOut))
def my_stats(days: int = Query(30, ge=7, le=180), db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.my_stats(days=days, db=db, user=user)


@router.get("/follow-ups", responses=doc(list[FollowUp]))
def my_follow_ups(days: int = 14, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.my_follow_ups(days=days, db=db, user=user)


@router.get("/jobs/{job_id}/tasks", responses=doc(list[JobTaskOut]))
def list_tasks(job_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.list_tasks(job_id=job_id, db=db, user=user)


@router.post("/jobs/{job_id}/tasks", status_code=201, responses=doc(JobTaskOut, 201))
def add_task(job_id: int, body: TaskIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.add_task(job_id=job_id, body=body, db=db, user=user)


@router.patch("/tasks/{tid}", responses=doc(JobTaskOut))
def patch_task(tid: int, body: TaskPatch, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.patch_task(tid=tid, body=body, db=db, user=user)


@router.delete("/tasks/{tid}", status_code=204)
def delete_task(tid: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.delete_task(tid=tid, db=db, user=user)


@router.get("/tasks", summary="Open tasks across all jobs, soonest first", responses=doc(list[OpenTaskOut]))
def all_tasks(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.all_tasks(db=db, user=user)
