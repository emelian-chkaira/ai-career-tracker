"""Reactive Resume integration: connect with an API key, list and import resumes, push the CV, fetch its PDF."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.responses import RrConnected, RrImported, RrPdf, RrPushed, RrResume, RrStatus, doc
from app.schemas.rr import ConnIn, PushIn
from app.usecases import rr as uc

router = APIRouter(prefix="/me/rr", tags=["reactive-resume"])


@router.get("", summary="Is Reactive Resume connected? (never returns the key)", responses=doc(RrStatus))
def status(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.status(db=db, user=user)


@router.put("", summary="Connect (the URL and key are checked before they are saved)", responses=doc(RrConnected))
def connect(body: ConnIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.connect(body=body, db=db, user=user)


@router.delete("", status_code=204)
def disconnect(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.disconnect(db=db, user=user)


@router.get("/resumes", responses=doc(list[RrResume]))
def resumes(db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.resumes(db=db, user=user)


@router.post("/import/{resume_id}", summary="Read a resume from Reactive Resume as a CV", responses=doc(RrImported))
def import_resume(resume_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.import_resume(resume_id=resume_id, db=db, user=user)


@router.post(
    "/push",
    status_code=201,
    summary="Create a new resume in Reactive Resume from this CV",
    responses=doc(RrPushed, 201),
)
def push(body: PushIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.push(body=body, db=db, user=user)


@router.get("/pdf/{resume_id}", summary="The PDF Reactive Resume renders for a resume", responses=doc(RrPdf))
def pdf(resume_id: str, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.pdf(resume_id=resume_id, db=db, user=user)
