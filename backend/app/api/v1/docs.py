"""CV Studio library: several CVs and cover letters per account."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.core.db import get_db
from app.core.deps import current_user
from app.models import User
from app.schemas.docs import DocIn, DocPatch
from app.schemas.responses import DocFull, DocMeta, Library, doc
from app.usecases import docs as uc

router = APIRouter(prefix="/me/docs", tags=["cv-library"])


@router.get("", summary="Your CVs and cover letters (metadata only)", responses=doc(Library))
def list_docs(kind: str | None = None, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.list_docs(kind=kind, user=user, db=db)


@router.post("", status_code=201, summary="Add a CV or a cover letter to the library", responses=doc(DocFull, 201))
def create(body: DocIn, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.create(body=body, user=user, db=db)


@router.get("/{doc_id}", summary="One document with its content", responses=doc(DocFull))
def read(doc_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.read(doc_id=doc_id, user=user, db=db)


@router.put("/{doc_id}", summary="Rename or save a document", responses=doc(DocMeta))
def save(doc_id: int, body: DocPatch, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.save(doc_id=doc_id, body=body, user=user, db=db)


@router.post(
    "/{doc_id}/default", summary="Use this CV for AI scoring when no CV is chosen for a job", responses=doc(DocMeta)
)
def make_default(doc_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.make_default(doc_id=doc_id, user=user, db=db)


@router.delete("/{doc_id}", status_code=204)
def remove(doc_id: int, user: User = Depends(current_user), db: Session = Depends(get_db)):
    return uc.remove(doc_id=doc_id, user=user, db=db)
