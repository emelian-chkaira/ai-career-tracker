"""Tailored CVs and cover letters kept per job (written by the user's chosen AI model)."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.cv_tailor import AutoIn, EditIn, FieldIn, PdfIn, RebuildIn, RunIn
from app.schemas.responses import AutoTailor, PdfOut, TailoredCv, TextOut, doc
from app.usecases import cv_tailor as uc

router = APIRouter(prefix="/me/tailor", tags=["cv"])


@router.post(
    "/field",
    summary="AI-assist ONE field of the CV (rewrites only; new numbers or skills are refused)",
    responses=doc(TextOut),
)
def field(body: FieldIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.field(body=body, db=db, user=user)


@router.get("/auto", summary="Automatic tailoring for followed jobs: current setting", responses=doc(AutoTailor))
def auto_get(user: User = Depends(current_user)):
    return uc.auto_get(user=user)


@router.put(
    "/auto", summary="Turn automatic tailor-and-rebuild on or off for the stages you choose", responses=doc(AutoTailor)
)
def auto_set(body: AutoIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.auto_set(body=body, db=db, user=user)


@router.get("/{job_id}", summary="The tailored CV kept for this job (404 when none)", responses=doc(TailoredCv))
def get_one(job_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.get_one(job_id=job_id, db=db, user=user)


@router.post("/{job_id}", summary="Tailor the saved CV to this job with the chosen AI model", responses=doc(TailoredCv))
def run(job_id: int, body: RunIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.run(job_id=job_id, body=body, db=db, user=user)


@router.post(
    "/{job_id}/rebuild",
    summary="AI-tailor the CV to this job and rebuild it as a new resume in Reactive Resume",
    responses=doc(TailoredCv),
)
def rebuild(job_id: int, body: RebuildIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.rebuild(job_id=job_id, body=body, db=db, user=user)


@router.post("/{job_id}/cover-letter", summary="Write a cover letter for this job", responses=doc(TailoredCv))
def cover(job_id: int, body: RunIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.cover(job_id=job_id, body=body, db=db, user=user)


@router.put(
    "/{job_id}", summary="Save edits (CV, template, cover letter) of the tailored version", responses=doc(TailoredCv)
)
def edit(job_id: int, body: EditIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.edit(job_id=job_id, body=body, db=db, user=user)


@router.delete("/{job_id}", status_code=204)
def drop(job_id: int, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.drop(job_id=job_id, db=db, user=user)


@router.post(
    "/{job_id}/pdf",
    summary="Build the PDF of the tailored CV (local compiler, or a public one with consent)",
    responses=doc(PdfOut),
)
def pdf(job_id: int, body: PdfIn, db: Session = Depends(get_db), user: User = Depends(current_user)):
    return uc.pdf(job_id=job_id, body=body, db=db, user=user)
