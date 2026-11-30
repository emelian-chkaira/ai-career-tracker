"""What the /fit endpoints do. No web framework here: routes call these."""

import threading

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Job, Task, User
from app.repositories import jobs as job_repo
from app.schemas.fit import CvIn, DraftIn, ScoreMany, ScoreOne
from app.services import docs_service as ds
from app.services import fit_service as fs
from app.services import llm_service as llm
from app.services import task_service
from app.services.ai_cfg import http_error, require


# ------------------------------------------------------------------ scores
def _need_cv(db: Session, user: User, cv_id: int | None = None) -> tuple[dict, str | None]:
    try:
        cv, name = ds.cv_for_scoring(db, user, cv_id)
    except ds.DocError as e:
        raise AppError(404, str(e)) from e
    if not cv:
        raise AppError(409, "Save your CV first (CV Studio, “Use for AI scoring”).")
    return cv, name


def _job(db: Session, jid: int) -> Job:
    j = job_repo.with_company(db, jid)
    if not j:
        raise AppError(404, "job not found")
    return j


def _run(tid: int):
    import logging

    from app.core.db import SessionLocal

    with SessionLocal() as db:
        t = db.get(Task, tid)
        p = t.payload or {}
        try:
            user = db.get(User, __import__("uuid").UUID(p["user_id"]))
            cfg = require(db, user, True, "x", "scoring")
            cv, cv_name = ds.cv_for_scoring(db, user, p.get("cv_id"))
            cv = cv or {}
            ids = p["job_ids"]
            st = dict(total=len(ids), done=0, scored=0, cached=0, failed=0)
            task_service.progress(db, t, **st)
            fails = 0
            known = fs.scores_for(db, user.id, ids)
            for jid in ids:
                j = job_repo.with_company(db, jid)
                if not j:
                    st["done"] += 1
                    continue
                before = known[jid].created_at if jid in known else None
                try:
                    r = fs.score_job(db, user, j, cfg, cv, cv_name=cv_name)
                    st["cached" if before is not None and before == r.created_at else "scored"] += 1
                    fails = 0
                except llm.LlmError as e:
                    st["failed"] += 1
                    st["error"] = str(e)[:200]
                    fails += 1
                    if e.kind == "config" or fails >= 4:
                        raise RuntimeError(f"The AI model keeps failing: {e}") from e
                st["done"] += 1
                task_service.progress(db, t, **st)
            task_service.finish(db, t)
        except Exception as e:
            db.rollback()
            logging.getLogger("fit").exception("fit batch failed")
            task_service.finish(db, db.get(Task, tid), str(e)[:300])


def get_cv(user: User, db: Session):
    cv = fs.get_cv(db, user)
    if cv is None:
        raise AppError(404, "no CV saved")
    return {"cv": cv, "updated_at": db.get(fs.UserCv, user.id).updated_at}


def put_cv(body: CvIn, user: User, db: Session):
    if not (
        body.cv.get("experience") or body.cv.get("skills") or body.cv.get("skill_groups") or body.cv.get("summary")
    ):
        raise AppError(400, "the CV looks empty")
    try:
        r = fs.put_cv(db, user, body.cv)
    except ValueError as e:
        raise AppError(400, str(e)) from e
    return {"ok": True, "updated_at": r.updated_at}


def delete_cv(user: User, db: Session):
    fs.delete_cv(db, user)


def get_draft(user: User, db: Session):
    d = fs.get_draft(db, user)
    if d is None:
        raise AppError(404, "no draft")
    return {"draft": d, "updated_at": db.get(fs.UserCvDraft, user.id).updated_at}


def put_draft(body: DraftIn, user: User, db: Session):
    try:
        r = fs.put_draft(db, user, body.draft)
    except ValueError as e:
        raise AppError(400, str(e)) from e
    return {"ok": True, "updated_at": r.updated_at}


def delete_draft(user: User, db: Session):
    fs.delete_draft(db, user)


def get_score(job_id: int, user: User, db: Session):
    r = fs.scores_for(db, user.id, [job_id]).get(job_id)
    if not r:
        raise AppError(404, "not scored yet")
    return fs.out(r)


def score_one(job_id: int, body: ScoreOne, user: User, db: Session):
    cv, name = _need_cv(db, user, body.cv_id)
    cfg = require(db, user, body.consent, "Your CV and the job posting", "scoring")
    j = _job(db, job_id)
    try:
        return fs.out(fs.score_job(db, user, j, cfg, cv, force=body.force, cv_name=name))
    except llm.LlmError as e:
        raise http_error(e, "The AI model failed") from e


def score_many(body: ScoreMany, user: User, db: Session):
    _need_cv(db, user, body.cv_id)
    require(db, user, body.consent, "Your CV and the job postings", "scoring")
    ids = list(dict.fromkeys(body.job_ids))
    t = Task(kind="fit_score", status="running", payload={"user_id": str(user.id), "job_ids": ids, "cv_id": body.cv_id})
    db.add(t)
    db.commit()
    threading.Thread(target=_run, args=(t.id,), daemon=True).start()
    return {"task_id": t.id}


def batch_status(tid: int, user: User, db: Session):
    t = db.get(Task, tid)
    if not t or t.kind != "fit_score" or (t.payload or {}).get("user_id") != str(user.id):
        raise AppError(404)
    return {"id": t.id, "status": t.status, "progress": t.progress, "error": t.error}
