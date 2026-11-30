"""What the /me endpoints do. No web framework here: routes call these."""

import datetime as dt

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Company, Job, SavedSearch, User, UserJob
from app.repositories import (
    mail as mail_repo,
)
from app.repositories import (
    notifications as notification_repo,
)
from app.repositories import (
    pipeline as pipeline_repo,
)
from app.repositories import (
    saved_searches as search_repo,
)
from app.schemas.me import SearchIn, StageIn
from app.services import jobs_service, tailor_service
from app.services import search_service as ss
from app.services import tracking_service as ts

STAGES = [
    "shortlisted",
    "applied",
    "screening",
    "assessment",
    "team_match",
    "interview",
    "final_round",
    "offer",
    "accepted",
    "rejected",
    "withdrawn",
    "skipped",
]

FREQUENCIES = ("off", "instant", "daily", "weekly")


def _search(db: Session, user: User, sid: int) -> SavedSearch:
    s = search_repo.owned(db, user.id, sid)
    if not s:
        raise AppError(404)
    return s


def _ss_out(s: SavedSearch):
    return {
        "id": s.id,
        "name": s.name,
        "params": s.params,
        "alert_frequency": s.alert_frequency,
        "channel_email": s.channel_email,
        "last_run_at": s.last_run_at,
        "created_at": s.created_at,
    }


def _validate(params):
    try:
        ss.SearchParams(**params)
    except Exception as e:
        raise AppError(422, f"invalid search params: {str(e)[:200]}") from e


def pipeline(db: Session, user: User):
    rows = pipeline_repo.entries(db, user.id)
    out = []
    from app.services import fit_service as fs

    ai = fs.scores_for(db, user.id, [j.id for _, j in rows])
    from app.services.gmail_service import web_link

    mails: dict[int, list] = {}  # extracted facts of the e-mails linked to each pipeline job, newest first
    for m in mail_repo.events_for_jobs(db, user.id, [j.id for _, j in rows]):
        mails.setdefault(m.job_id, []).append(
            {
                "id": m.id,
                "subject": m.subject,
                "sender": m.sender,
                "received_at": m.received_at,
                "category": m.category,
                "summary": m.summary,
                "status": m.status,
                "link": web_link(m.message_id),
            }
        )
    for uj, j in rows:
        o = jobs_service.to_out(j, user, {j.id: uj.stage}, ai=fs.out(ai.get(j.id))).model_dump(mode="json")
        o.update(ts.view(uj))
        o["updated_at"] = uj.updated_at
        o["emails"] = mails.get(j.id, [])
        out.append(o)
    return {"stages": STAGES, "items": out}


def set_stage(job_id: int, body: StageIn, db: Session, user: User):
    if body.stage and body.stage not in STAGES:
        raise AppError(400, "bad stage")
    if not db.get(Job, job_id):
        raise AppError(404, "job not found")
    uj = pipeline_repo.get(db, user.id, job_id) or UserJob(user_id=user.id, job_id=job_id, stage=None)
    ts.change_stage(db, user.id, job_id, body.stage or uj.stage or "shortlisted", uj=uj)
    if body.notes is not None:
        uj.notes = body.notes
    db.commit()
    try:
        tailor_service.queue_if_auto(
            db, user, job_id, uj.stage
        )  # followed job: tailor + rebuild in the background when the user opted in
    except Exception:
        db.rollback()
    return {"job_id": job_id, **ts.view(uj)}


def remove_from_pipeline(job_id: int, db: Session, user: User):
    pipeline_repo.remove(db, user.id, job_id)
    db.commit()


def list_searches(db: Session, user: User):
    return [_ss_out(s) for s in search_repo.for_user(db, user.id, newest_first=True)]


def create_search(body: SearchIn, db: Session, user: User):
    if body.alert_frequency not in FREQUENCIES:
        raise AppError(400, "bad frequency")
    if search_repo.count(db, user.id) >= 25:
        raise AppError(400, "limit of 25 saved searches reached")
    _validate(body.params)
    s = SavedSearch(
        user_id=user.id,
        name=body.name.strip()[:120] or "Saved search",
        params=body.params,
        alert_frequency=body.alert_frequency,
        channel_email=body.channel_email,
        last_run_at=dt.datetime.now(dt.UTC),
    )
    db.add(s)
    db.commit()
    return _ss_out(s)


def update_search(sid: int, body: dict, db: Session, user: User):
    s = _search(db, user, sid)
    for k in ("name", "alert_frequency", "channel_email", "params"):
        if k in body:
            if k == "alert_frequency" and body[k] not in FREQUENCIES:
                raise AppError(400, "bad frequency")
            if k == "params":
                _validate(body[k])
            setattr(s, k, body[k])
    db.commit()
    return _ss_out(s)


def delete_search(sid: int, db: Session, user: User):
    db.delete(_search(db, user, sid))
    db.commit()


def preview_search(sid: int, db: Session, user: User):
    s = _search(db, user, sid)
    return jobs_service.search(db, ss.SearchParams(**{**s.params, "limit": 10}), user)


def notifications(unread: bool = False, limit: int = 30, *, db: Session, user: User):
    rows = notification_repo.latest(db, user.id, unread, limit)
    return {
        "unread": notification_repo.unread_count(db, user.id),
        "items": [
            {
                "id": n.id,
                "kind": n.kind,
                "title": n.title,
                "body": n.body,
                "data": n.data,
                "read": n.read,
                "created_at": n.created_at,
            }
            for n in rows
        ],
    }


def mark_read(nid: int, db: Session, user: User):
    n = notification_repo.owned(db, user.id, nid)
    if n:
        n.read = True
        db.commit()


def mark_all(db: Session, user: User):
    notification_repo.mark_all_read(db, user.id)
    db.commit()


def following(db: Session, user: User):
    out = []
    for s in search_repo.follows(db, user.id):
        c = db.get(Company, int(s.params["follow_company"]))
        if c:
            out.append({"company_id": c.id, "name": c.name, "search_id": s.id, "alert_frequency": s.alert_frequency})
    return out


def follow(company_id: int, db: Session, user: User):
    c = db.get(Company, company_id)
    if not c:
        raise AppError(404, "company not found")
    for s in search_repo.for_user(db, user.id):
        if (s.params or {}).get("follow_company") == company_id:
            return {"search_id": s.id}
    s = SavedSearch(
        user_id=user.id,
        name=f"New jobs at {c.name}",
        params={"company_id": company_id, "follow_company": company_id, "category": None},
        alert_frequency="daily",
    )
    db.add(s)
    db.commit()
    return {"search_id": s.id}


def unfollow(company_id: int, db: Session, user: User):
    for s in search_repo.for_user(db, user.id):
        if (s.params or {}).get("follow_company") == company_id:
            db.delete(s)
    db.commit()
