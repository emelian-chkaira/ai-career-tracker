"""Per-job assistant chat."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.assistant import AskIn
from app.schemas.responses import ChatLog, Exchange, doc
from app.usecases import assistant as uc

router = APIRouter(prefix="/me/assistant", tags=["assistant"])


@router.get("/{job_id}", summary="The conversation about this job", responses=doc(ChatLog))
def get_chat(job_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.get_chat(job_id=job_id, db=db, user=user)


@router.post("/{job_id}", summary="Ask the assistant something about this job", responses=doc(Exchange))
def ask(job_id: int, body: AskIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.ask(job_id=job_id, body=body, db=db, user=user)


@router.delete("/{job_id}", status_code=204)
def clear(job_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.clear(job_id=job_id, db=db, user=user)
