"""What the /cv_coach endpoints do. No web framework here: routes call these."""

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import User
from app.repositories import jobs as job_repo
from app.schemas.cv_coach import ApplyIn, ChatIn
from app.services import coach_service as cs
from app.services import fit_service as fs
from app.services import llm_service as llm
from app.services.ai_cfg import http_error, require


def chat(body: ChatIn, db: Session, user: User):
    cv = fs.get_cv(db, user)
    if cv is None:
        raise AppError(400, "Save your CV for AI first (CV Studio).")
    cfg = require(db, user, body.consent, "Your CV and what you tell the coach", "coach")
    job = job_repo.with_company(db, body.job_id) if body.job_id else None
    try:
        return cs.chat(db, user, job, cfg, cv, body.history, body.message)
    except llm.LlmError as e:
        raise http_error(e, "The CV coach could not answer") from e


def gaps(job_id: int, db: Session, user: User):
    cv = fs.get_cv(db, user) or {}
    job = job_repo.with_company(db, job_id)
    if not job:
        raise AppError(404, "job not found")
    return {"missing": cs.missing_for(cv, job)}


def apply(body: ApplyIn, db: Session, user: User):
    cv = fs.get_cv(db, user)
    if cv is None:
        raise AppError(400, "no CV saved")
    new = cs.apply(cv, body.proposals)
    try:
        fs.put_cv(db, user, new)
    except ValueError as e:
        raise AppError(400, str(e)) from e
    return {"ok": True, "skills": len(new.get("skills") or []), "projects": len(new.get("projects") or [])}
