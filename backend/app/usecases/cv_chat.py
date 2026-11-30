"""What the /cv_chat endpoints do. No web framework here: routes call these."""

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Job, User
from app.repositories import jobs as job_repo
from app.schemas.cv_chat import ChatIn, SuggestIn
from app.services import chat_service as cs
from app.services import docs_service as ds
from app.services import fit_service as fs
from app.services import llm_service as llm
from app.services.ai_cfg import http_error, require


def _job(db: Session, jid: int | None) -> Job | None:
    if jid is None:
        return None
    j = job_repo.with_company(db, jid)
    if not j:
        raise AppError(404, "job not found")
    return j


def chat(body: ChatIn, db: Session, user: User):
    if not (body.cv.get("experience") or body.cv.get("skills") or body.cv.get("summary")):
        raise AppError(400, "Open a CV first.")
    cfg = require(db, user, body.consent, "Your CV, the job posting and what you type", "coach")
    job = _job(db, body.job_id)
    try:
        if body.target == "cover":
            return cs.chat_cover(
                user, job, cfg, body.cv, body.letter, body.history, body.message, ds.letter_examples(db, user)
            )
        return cs.chat_cv(user, job, cfg, body.cv, body.history, body.message)
    except llm.LlmError as e:
        raise http_error(e, "The assistant could not answer") from e


def suggest(job_id: int, body: SuggestIn, db: Session, user: User):
    job = _job(db, job_id)
    assert job
    score = fs.scores_for(db, user.id, [job_id]).get(job_id)
    return {
        "job": {"id": job.id, "title": job.title, "company": job.company.name},
        "suggestions": cs.suggestions(body.cv, job, fs.out(score)),
    }
