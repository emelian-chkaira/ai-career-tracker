"""Chat with the AI to add missing skills, bullets or projects to the stored CV (every addition is reviewed by the user)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.cv_coach import ApplyIn, ChatIn
from app.schemas.responses import CoachApplied, CoachReply, MissingTerms, doc
from app.usecases import cv_coach as uc

router = APIRouter(prefix="/me/cv-coach", tags=["cv-coach"])


@router.post("", summary="Tell the AI what you can do; get CV additions to review", responses=doc(CoachReply))
def chat(body: ChatIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.chat(body=body, db=db, user=user)


@router.get(
    "/gaps/{job_id}",
    summary="What this posting asks for that your CV does not show (no AI call)",
    responses=doc(MissingTerms),
)
def gaps(job_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.gaps(job_id=job_id, db=db, user=user)


@router.post(
    "/apply", summary="Write the accepted (and edited) additions into the stored CV", responses=doc(CoachApplied)
)
def apply(body: ApplyIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.apply(body=body, db=db, user=user)
