"""What the /cv_coach endpoints do. No web framework here: routes call these."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.models import Job, User
from app.services import coach_service as cs, fit_service as fs, llm_service as llm
from app.services.ai_cfg import require, http_error
from app.core.errors import AppError
from app.schemas.cv_coach import ApplyIn, ChatIn


def chat(body: ChatIn, db: Session, user: User):
    cv = fs.get_cv(db, user)
    if cv is None: raise AppError(400, "Save your CV for AI first (CV Studio).")
    cfg = require(db, user, body.consent, "Your CV and what you tell the coach", "coach")
    job = db.scalar(select(Job).where(Job.id == body.job_id).options(selectinload(Job.company))) if body.job_id else None
    try: return cs.chat(db, user, job, cfg, cv, body.history, body.message)
    except llm.LlmError as e: raise http_error(e, "The CV coach could not answer")


def gaps(job_id: int, db: Session, user: User):
    cv = fs.get_cv(db, user) or {}
    job = db.scalar(select(Job).where(Job.id == job_id).options(selectinload(Job.company)))
    if not job: raise AppError(404, "job not found")
    return {"missing": cs.missing_for(cv, job)}


def apply(body: ApplyIn, db: Session, user: User):
    cv = fs.get_cv(db, user)
    if cv is None: raise AppError(400, "no CV saved")
    new = cs.apply(cv, body.proposals)
    try: fs.put_cv(db, user, new)
    except ValueError as e: raise AppError(400, str(e))
    return {"ok": True, "skills": len(new.get("skills") or []), "projects": len(new.get("projects") or [])}
