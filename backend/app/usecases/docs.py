"""What the /docs endpoints do. No web framework here: routes call these."""

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import User
from app.schemas.docs import DocIn, DocPatch
from app.services import docs_service as ds


def _err(e: ds.DocError) -> AppError:
    return AppError(404 if str(e) == "not found" else 400, str(e))


def list_docs(kind: str | None = None, *, user: User, db: Session):
    if kind not in (None, "cv", "cover"):
        raise AppError(400, "kind must be cv or cover")
    return {"docs": ds.list_docs(db, user, kind), "folders": ds.folders(db, user)}


def create(body: DocIn, user: User, db: Session):
    try:
        r = ds.create(db, user, body.kind, body.name, body.data, body.job_id, body.make_default, folder=body.folder)
    except ds.DocError as e:
        raise _err(e) from e
    return ds.full(r)


def read(doc_id: int, user: User, db: Session):
    try:
        return ds.full(ds.get(db, user, doc_id))
    except ds.DocError as e:
        raise _err(e) from e


def save(doc_id: int, body: DocPatch, user: User, db: Session):
    try:
        r = ds.update(db, user, doc_id, body.name, body.data, body.job_id, body.folder)
    except ds.DocError as e:
        raise _err(e) from e
    return ds._meta(r)


def make_default(doc_id: int, user: User, db: Session):
    try:
        return ds._meta(ds.set_default(db, user, doc_id))
    except ds.DocError as e:
        raise _err(e) from e


def remove(doc_id: int, user: User, db: Session):
    try:
        ds.delete(db, user, doc_id)
    except ds.DocError as e:
        raise _err(e) from e
