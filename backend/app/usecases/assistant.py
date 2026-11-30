"""What the /assistant endpoints do. No web framework here: routes call these."""

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Job, User
from app.repositories import jobs as job_repo
from app.schemas.assistant import AskIn
from app.services import assistant_service as sv
from app.services import llm_service as llm
from app.services.ai_cfg import http_error, require


def _job(db: Session, jid: int) -> Job:
    j = job_repo.with_company(db, jid)
    if not j:
        raise AppError(404, "job not found")
    return j


def get_chat(job_id: int, db: Session, user: User):
    _job(db, job_id)
    return {"messages": [sv.out(m) for m in sv.history(db, user, job_id)]}


def ask(job_id: int, body: AskIn, db: Session, user: User):
    j = _job(db, job_id)
    cfg = require(db, user, body.consent, "Your question, the job posting and the context you selected", "assistant")
    try:
        u, a = sv.ask(db, user, j, cfg, body.message, {"cv": body.cv, "notes": body.notes, "emails": body.emails})
    except llm.LlmError as e:
        raise http_error(e, "The assistant could not answer") from e
    return {"user": sv.out(u), "assistant": sv.out(a)}


def clear(job_id: int, db: Session, user: User):
    sv.clear(db, user, job_id)
