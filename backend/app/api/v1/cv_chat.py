"""CV Studio chat: ask the AI to change the CV or the cover letter; nothing is saved here, the studio shows the result for review."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.cv_chat import ChatIn, SuggestIn
from app.schemas.responses import CvChatReply, Suggestions, doc
from app.usecases import cv_chat as uc

router = APIRouter(prefix="/me/cv-chat", tags=["cv-chat"])


@router.post(
    "", summary="Ask the AI to change your CV or cover letter; returns a reviewable result", responses=doc(CvChatReply)
)
def chat(body: ChatIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.chat(body=body, db=db, user=user)


@router.post("/suggest/{job_id}", summary="Suggested changes for one job (no AI call)", responses=doc(Suggestions))
def suggest(job_id: int, body: SuggestIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.suggest(job_id=job_id, body=body, db=db, user=user)
