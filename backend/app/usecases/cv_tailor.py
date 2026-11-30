"""What the /cv_tailor endpoints do. No web framework here: routes call these."""

import base64

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.cvtools import latexcv
from app.models import Job, User
from app.repositories import jobs as job_repo
from app.schemas.cv_tailor import AutoIn, EditIn, FieldIn, PdfIn, RebuildIn, RunIn
from app.services import fit_service as fs
from app.services import llm_service as llm
from app.services import tailor_service as ts
from app.services.ai_cfg import http_error, require


def _job(db: Session, jid: int) -> Job:
    j = job_repo.with_company(db, jid)
    if not j:
        raise AppError(404, "job not found")
    return j


def _ready(db, user, consent, what, task="tailoring"):
    cv = fs.get_cv(db, user)
    if cv is None:
        raise AppError(409, "Save your CV first (CV Studio, “Use for AI scoring”).")
    return cv, require(db, user, consent, what, task)


def field(body: FieldIn, db: Session, user: User):
    if not body.text.strip():
        raise AppError(400, "nothing to rewrite")
    cv, cfg = _ready(db, user, body.consent, "improve this field")
    try:
        new, bad = ts.rewrite_field(cfg, cv, body.text, body.instruction, body.kind)
    except llm.LlmError as e:
        raise http_error(e, "AI rewrite failed") from e
    if bad:
        raise AppError(
            422,
            "The rewrite added facts your CV does not contain ("
            + ", ".join(bad)
            + "), so it was dropped. Try a different instruction.",
        )
    return {"text": new}


def auto_get(user: User):
    return {**ts.auto_cfg(user), "available_stages": list(ts.AUTO_STAGES)}


def auto_set(body: AutoIn, db: Session, user: User):
    if body.on:
        cfg = require(db, user, True, "tailor your CV", "tailoring")  # needs a chosen model
        if cfg.external and not body.consent:
            raise AppError(
                400,
                "Automatic tailoring sends your CV and each posting to your AI provider. Tick the consent box, or choose a local Ollama model.",
            )
    return {
        **ts.set_auto(db, user, body.on, body.stages, body.push_rr, body.consent),
        "available_stages": list(ts.AUTO_STAGES),
    }


def get_one(job_id: int, db: Session, user: User):
    r = ts.get(db, user, job_id)
    if not r:
        raise AppError(404, "no tailored CV for this job yet")
    return ts.view(r)


def run(job_id: int, body: RunIn, db: Session, user: User):
    j = _job(db, job_id)
    cv, cfg = _ready(db, user, body.consent, "tailor your CV")
    try:
        return ts.view(ts.tailor(db, user, j, cfg, cv))
    except llm.LlmError as e:
        raise http_error(e, "AI tailoring failed") from e


def rebuild(job_id: int, body: RebuildIn, db: Session, user: User):
    j = _job(db, job_id)
    cv, cfg = _ready(db, user, body.consent, "tailor your CV")
    try:
        return ts.rebuild(db, user, j, cfg, cv, body.push)
    except llm.LlmError as e:
        raise http_error(e, "AI tailoring failed") from e


def cover(job_id: int, body: RunIn, db: Session, user: User):
    j = _job(db, job_id)
    cv, cfg = _ready(db, user, body.consent, "write the cover letter")
    try:
        return ts.view(ts.letter(db, user, j, cfg, cv, body.tone, body.extra))
    except llm.LlmError as e:
        raise http_error(e, "AI cover letter failed") from e


def edit(job_id: int, body: EditIn, db: Session, user: User):
    r = ts.get(db, user, job_id)
    _job(db, job_id)
    if body.template and body.template not in ts.TEMPLATES:
        raise AppError(400, "unknown template")
    cv = body.cv or (ts.view(r)["cv"] if r else fs.get_cv(db, user))
    if cv is None:
        raise AppError(409, "Save your CV first.")
    if body.paper and body.paper not in ("a4", "letter"):
        raise AppError(400, "unknown paper size")
    report = {**(r.report or {}), "paper": body.paper} if (r and body.paper) else None
    return ts.view(ts.save(db, user, job_id, cv, body.template, report=report, cover_letter=body.cover_letter))


def drop(job_id: int, db: Session, user: User):
    r = ts.get(db, user, job_id)
    if r:
        db.delete(r)
        db.commit()


def pdf(job_id: int, body: PdfIn, db: Session, user: User):
    r = ts.get(db, user, job_id)
    if not r:
        raise AppError(404, "no tailored CV for this job yet")
    if body.mode == "public" and not body.allow_public:
        raise AppError(400, "sending the CV to a public LaTeX service needs allow_public=true")
    src = ts.view(r)["latex"]
    if not latexcv.is_safe(src):
        raise AppError(400, "LaTeX contains disallowed commands")
    out = latexcv.compile_any(src, body.mode if body.mode in ("local", "public", "auto") else "auto")
    if not out["pdf"]:
        raise AppError(422, {"error": out["error"] or "compilation failed", "local_available": out["local_available"]})
    return {"pdf_b64": base64.b64encode(out["pdf"]).decode(), "engine": out["engine"], "bytes": len(out["pdf"])}
