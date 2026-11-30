"""What the /assistant endpoints do. No web framework here: routes call these."""
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload
from app.models import Job, User
from app.services import assistant_service as sv, llm_service as llm
from app.services.ai_cfg import require, http_error
from app.core.errors import AppError
from app.schemas.assistant import AskIn


def _job(db: Session, jid: int) -> Job:
    j = db.scalar(select(Job).where(Job.id == jid).options(selectinload(Job.company)))
    if not j: raise AppError(404, "job not found")
    return j


def get_chat(job_id: int, db: Session, user: User):
    _job(db, job_id); return {"messages": [sv.out(m) for m in sv.history(db, user, job_id)]}


def ask(job_id: int, body: AskIn, db: Session, user: User):
    j = _job(db, job_id); cfg = require(db, user, body.consent, "Your question, the job posting and the context you selected", "assistant")
    try: u, a = sv.ask(db, user, j, cfg, body.message, {"cv": body.cv, "notes": body.notes, "emails": body.emails})
    except llm.LlmError as e: raise http_error(e, "The assistant could not answer")
    return {"user": sv.out(u), "assistant": sv.out(a)}


def clear(job_id: int, db: Session, user: User):
    sv.clear(db, user, job_id)
