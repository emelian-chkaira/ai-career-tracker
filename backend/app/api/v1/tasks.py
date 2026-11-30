from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from app.core.db import get_db
from app.usecases import tasks as uc

router = APIRouter(prefix="/tasks", tags=["tasks"])


@router.get("/{tid}", summary="Progress of a queued task (e.g. a live search)")
def task(tid: int, db: Session = Depends(get_db)):
    return uc.task(tid=tid, db=db)
