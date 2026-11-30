"""What the /rr endpoints do. No web framework here: routes call these."""

import base64

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import User
from app.schemas.rr import ConnIn, PushIn
from app.services import rr_service as rr


def _wrap(fn, *a):
    try:
        return fn(*a)
    except rr.RrError as e:
        raise AppError(e.status, str(e)) from e


def status(db: Session, user: User):
    c = rr.get_conn(db, user.id)
    return {"connected": bool(c), "base_url": c.base_url if c else None, "default_url": rr.HOSTED}


def connect(body: ConnIn, db: Session, user: User):
    c = _wrap(rr.save_conn, db, user.id, body.base_url, body.api_key)
    return {"connected": True, "base_url": c.base_url}


def disconnect(db: Session, user: User):
    rr.delete_conn(db, user.id)


def resumes(db: Session, user: User):
    return _wrap(rr.list_resumes, db, user.id)


def import_resume(resume_id: str, db: Session, user: User):
    if not resume_id.replace("-", "").isalnum():
        raise AppError(400, "bad resume id")
    return {"cv": _wrap(rr.fetch_cv, db, user.id, resume_id)}


def push(body: PushIn, db: Session, user: User):
    return _wrap(rr.push_cv, db, user.id, body.cv, body.template, body.paper, body.name)


def pdf(resume_id: str, db: Session, user: User):
    if not resume_id.replace("-", "").isalnum():
        raise AppError(400, "bad resume id")
    return {"pdf_b64": base64.b64encode(_wrap(rr.pdf, db, user.id, resume_id)).decode()}
