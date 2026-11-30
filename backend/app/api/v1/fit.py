"""The user's stored CV and AI fit scores (how well each job matches that CV)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.usecases import fit as uc
from app.schemas.fit import CvIn, DraftIn, ScoreMany, ScoreOne

router = APIRouter(prefix="/me", tags=["fit"])


@router.get("/cv", summary="The CV kept on the server for AI features (404 when none)")
def get_cv(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.get_cv(user=user, db=db)


@router.put("/cv", summary="Save the CV (encrypted at rest) so fit scoring and tailoring can use it")
def put_cv(body: CvIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.put_cv(body=body, user=user, db=db)


@router.delete("/cv", status_code=204)
def delete_cv(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.delete_cv(user=user, db=db)


@router.get("/cv/draft", summary="CV Studio's working copy for this account (404 when none)")
def get_draft(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.get_draft(user=user, db=db)


@router.put("/cv/draft", summary="Save CV Studio's working copy (encrypted, per account)")
def put_draft(body: DraftIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.put_draft(body=body, user=user, db=db)


@router.delete("/cv/draft", status_code=204)
def delete_draft(user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.delete_draft(user=user, db=db)


@router.get("/fit/{job_id}", summary="The cached score of one job (404 when not scored yet)")
def get_score(job_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.get_score(job_id=job_id, user=user, db=db)


@router.post("/fit/{job_id}", summary="Score one job against the saved CV (waits for the model, usually a few seconds)")
def score_one(job_id: int, body: ScoreOne, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.score_one(job_id=job_id, body=body, user=user, db=db)


@router.post("/fit-batch", status_code=202, summary="Score several jobs in the background (cached ones are skipped)")
def score_many(body: ScoreMany, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.score_many(body=body, user=user, db=db)


@router.get("/fit-batch/{tid}")
def batch_status(tid: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.batch_status(tid=tid, user=user, db=db)
