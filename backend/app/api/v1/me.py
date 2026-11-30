"""Everything that belongs to the signed-in user: pipeline, saved searches (alerts), notifications."""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.jobs import SearchOut
from app.schemas.me import SearchIn, StageIn
from app.schemas.responses import (
    FollowedCompany,
    NotificationsOut,
    PipelineOut,
    SavedSearchOut,
    SearchRef,
    StageOut,
    doc,
)
from app.usecases import me as uc

router = APIRouter(prefix="/me", tags=["me"])


@router.get("/pipeline", responses=doc(PipelineOut))
def pipeline(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.pipeline(db=db, user=user)


@router.put("/jobs/{job_id}", responses=doc(StageOut))
def set_stage(job_id: int, body: StageIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.set_stage(job_id=job_id, body=body, db=db, user=user)


@router.delete("/jobs/{job_id}", status_code=204)
def remove_from_pipeline(job_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.remove_from_pipeline(job_id=job_id, db=db, user=user)


@router.get("/searches", responses=doc(list[SavedSearchOut]))
def list_searches(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.list_searches(db=db, user=user)


@router.post("/searches", status_code=201, responses=doc(SavedSearchOut, 201))
def create_search(body: SearchIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.create_search(body=body, db=db, user=user)


@router.patch("/searches/{sid}", responses=doc(SavedSearchOut))
def update_search(sid: int, body: dict, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.update_search(sid=sid, body=body, db=db, user=user)


@router.delete("/searches/{sid}", status_code=204)
def delete_search(sid: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.delete_search(sid=sid, db=db, user=user)


@router.get("/searches/{sid}/preview", responses=doc(SearchOut))
def preview_search(sid: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.preview_search(sid=sid, db=db, user=user)


@router.get("/notifications", responses=doc(NotificationsOut))
def notifications(
    unread: bool = False,
    limit: int = Query(30, le=100),
    db: Session = Depends(get_db),
    user: User = Depends(current_user),
):
    return uc.notifications(unread=unread, limit=limit, db=db, user=user)


@router.post("/notifications/{nid}/read", status_code=204)
def mark_read(nid: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.mark_read(nid=nid, db=db, user=user)


@router.post("/notifications/read-all", status_code=204)
def mark_all(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.mark_all(db=db, user=user)


@router.get("/following", responses=doc(list[FollowedCompany]))
def following(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.following(db=db, user=user)


@router.post(
    "/following/{company_id}",
    status_code=201,
    summary="Get an alert whenever this employer posts a new job",
    responses=doc(SearchRef, 201),
)
def follow(company_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.follow(company_id=company_id, db=db, user=user)


@router.delete("/following/{company_id}", status_code=204)
def unfollow(company_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.unfollow(company_id=company_id, db=db, user=user)
