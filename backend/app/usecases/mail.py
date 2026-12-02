"""What the /mail endpoints do. No web framework here: routes call these."""

import threading
import uuid

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.netguard import check_url
from app.core.secretbox import seal, unseal
from app.models import Job, MailAccount, MailEvent, Task, User, UserAiSettings
from app.repositories import mail as repo
from app.schemas.mail import AiIn, Bulk, EventPatch, SyncIn
from app.services import (
    gmail_service as gm,
)
from app.services import (
    llm_service as llm,
)
from app.services import (
    mail_classifier as mc,
)
from app.services import (
    mail_service as ms,
)
from app.services import (
    task_service,
)
from app.services.ai_cfg import STYLE_TONES, TASKS, cfg_of, http_error


# ------------------------------------------------------------------ mailboxes
def _acc(a: MailAccount) -> dict:
    return {
        "id": a.id,
        "provider": a.provider,
        "label": a.label,
        "host": a.host,
        "port": a.port,
        "username": a.username,
        "folder": a.folder,
        "days_back": a.days_back,
        "last_sync_at": a.last_sync_at,
        "last_error": a.last_error,
    }


def _mine(db: Session, user: User, aid: int) -> MailAccount:
    a = repo.account(db, user.id, aid)
    if not a:
        raise AppError(404, "mailbox not found")
    return a


def _need_consent(cfg: llm.Cfg, consent: bool):
    if cfg.external and not consent:
        raise AppError(
            400,
            f"Your e-mails are sent to {llm.PROVIDERS[cfg.provider]['label']} to be analysed. Confirm with consent=true, or choose a local Ollama model.",
        )


def _run_sync(tid: int):
    import logging

    from app.core.db import SessionLocal
    from app.workers import tasks

    with SessionLocal() as db:
        t = db.get(Task, tid)
        try:
            tasks.mail_sync(t, db)
            task_service.finish(db, t)
        except Exception as e:
            db.rollback()
            logging.getLogger("mail").exception("mail sync failed")
            task_service.finish(db, db.get(Task, tid), str(e)[:300])


# ------------------------------------------------------------------ events: review inbox
def _ev(e: MailEvent, jobs: dict, companies: dict) -> dict:
    j = jobs.get(e.job_id)
    return {
        "id": e.id,
        "category": e.category,
        "company": e.company,
        "role": e.role,
        "location": e.location,
        "event_date": e.event_date,
        "summary": e.summary,
        "subject": e.subject,
        "sender": e.sender,
        "received_at": e.received_at,
        "confidence": e.confidence,
        "classifier": e.classifier,
        "status": e.status,
        "company_id": e.company_id,
        "company_known": companies.get(e.company_id),
        "job_id": e.job_id,
        "job": j,
        "suggested_stage": mc.STAGE_OF.get(e.category),
        "archived": e.archived_at is not None,
    }


def _event(db: Session, user: User, eid: int) -> MailEvent:
    e = repo.event(db, user.id, eid)
    if not e:
        raise AppError(404)
    return e


def _accept(db: Session, user: User, e: MailEvent) -> str | None:
    mc.add_applied_job(db, user.id, e)
    stage = mc.apply_stage(db, user.id, e)
    e.status = "accepted"
    return stage


def providers():
    return [dict(id=k, **v) for k, v in llm.PROVIDERS.items()]


def get_ai(user: User, db: Session):
    s = db.get(UserAiSettings, user.id)
    prov = s.provider if s and s.provider in llm.PROVIDERS else None
    default = (s.model if s else None) or (
        llm.PROVIDERS[prov]["models"][0] if prov and llm.PROVIDERS[prov]["models"] else None
    )
    tm = dict(s.task_models or {}) if s else {}
    return {
        "provider": prov,
        "model": s.model if s else None,
        "base_url": s.base_url if s else None,
        "has_key": bool(s and s.api_key_enc),
        "task_models": tm,
        "style": dict(s.style or {}) if s else {},
        "tasks": list(TASKS),
        "tones": list(STYLE_TONES),
        "resolved": {t: tm.get(t) or default for t in TASKS} if prov else {},
    }


def put_ai(body: AiIn, user: User, db: Session):
    if body.provider not in llm.PROVIDERS:
        raise AppError(400, "unknown provider")
    if body.base_url:
        check_url(body.base_url)
    s = db.get(UserAiSettings, user.id) or UserAiSettings(user_id=user.id)
    s.provider, s.model, s.base_url = (
        body.provider,
        (body.model or "").strip() or None,
        (body.base_url or "").strip() or None,
    )
    if body.api_key is not None:
        s.api_key_enc = seal(body.api_key.strip()) if body.api_key.strip() else None
    if body.task_models is not None:
        s.task_models = {k: v.strip()[:120] for k, v in body.task_models.items() if k in TASKS and v.strip()}
    if body.style is not None:
        st = body.style
        s.style = {
            "tone": st.get("tone") if st.get("tone") in STYLE_TONES else None,
            "formality": st.get("formality") if st.get("formality") in ("formal", "neutral", "informal") else None,
            "language": str(st.get("language") or "")[:40] or None,
            "avoid": [str(x)[:30] for x in (st.get("avoid") or [])[:20] if str(x).strip()],
            "instructions": str(st.get("instructions") or "")[:600] or None,
        }
        s.style = {k: v for k, v in s.style.items() if v}
    db.add(s)
    db.commit()
    return get_ai(user, db)


def test_ai(user: User, db: Session):
    cfg = cfg_of(db, user)
    if cfg.base_url:
        check_url(cfg.base_url)
    try:
        return llm.test(cfg)
    except llm.LlmError as e:
        raise http_error(e, "The AI test failed") from e


def accounts(user: User, db: Session):
    return [_acc(a) for a in repo.accounts(db, user.id)]


def del_account(aid: int, user: User, db: Session):
    db.delete(_mine(db, user, aid))
    db.commit()


def test_account(aid: int, user: User, db: Session):
    a = _mine(db, user, aid)
    try:
        return gm.test(unseal(a.secret_enc) or "")
    except ms.MailError as e:
        raise AppError(400, str(e)) from e


def gmail_status():
    return {"configured": gm.configured(), "redirect_uri": gm.redirect_uri(), "scope": "gmail.modify"}


def gmail_start(user: User):
    try:
        return {"url": gm.auth_url(str(user.id))}
    except ms.MailError as e:
        raise AppError(400, str(e)) from e


def sync(body: SyncIn, user: User, db: Session):
    a = _mine(db, user, body.account_id)
    cfg = cfg_of(db, user, "inbox")
    if not cfg.configured:
        raise AppError(400, "Choose an AI model first: open the web app, Inbox, AI model.")
    _need_consent(cfg, body.consent)
    # runs in this process (not the crawler queue), so reading your mailbox never waits behind company scans
    t = Task(
        kind="mail_sync",
        status="running",
        payload={
            "user_id": str(user.id),
            "account_id": a.id,
            "days": body.days or a.days_back,
            "auto_apply": body.auto_apply,
            "auto_archive": body.auto_archive,
        },
    )
    db.add(t)
    db.commit()
    threading.Thread(target=_run_sync, args=(t.id,), daemon=True).start()
    return {"task_id": t.id}


def sync_history(user: User, db: Session):
    return [
        {
            "id": t.id,
            "status": t.status,
            "at": t.created_at,
            "finished_at": t.finished_at,
            "error": t.error,
            "stats": {
                k: v
                for k, v in (t.progress or {}).items()
                if k in ("scanned", "skipped", "found", "duplicate", "ai_failed", "auto_applied", "archived")
            },
        }
        for t in repo.syncs(db, user.id)
    ]


def sync_status(tid: int, user: User, db: Session):
    t = repo.sync(db, user.id, tid)
    if not t:
        raise AppError(404)
    return {"id": t.id, "status": t.status, "progress": t.progress, "error": t.error}


def events(
    status: str | None = None,
    category: str | None = None,
    q: str | None = None,
    job_id: int | None = None,
    *,
    user: User,
    db: Session,
):
    rows = repo.events(db, user.id, status=status, category=category, text=q, job_id=job_id)
    jobs = repo.job_titles(db, [r.job_id for r in rows if r.job_id]) if rows else {}
    comps = repo.company_names(db, [r.company_id for r in rows if r.company_id]) if rows else {}
    counts = {"category": repo.counts_by(db, user.id, "category"), "status": repo.counts_by(db, user.id, "status")}
    return {"items": [_ev(e, jobs, comps) for e in rows], "counts": counts}


def patch_event(eid: int, body: EventPatch, user: User, db: Session):
    e = _event(db, user, eid)
    if body.category:
        if body.category not in mc.CATEGORIES:
            raise AppError(400, "unknown category")
        e.category = body.category
    if body.company is not None:
        e.company = body.company or None
    if body.role is not None:
        e.role = body.role or None
    if body.unlink_job:
        e.job_id = None
    elif body.job_id:
        if not db.get(Job, body.job_id):
            raise AppError(404, "job not found")
        e.job_id = body.job_id
    db.commit()
    return {"ok": True}


def accept(eid: int, user: User, db: Session):
    e = _event(db, user, eid)
    stage = _accept(db, user, e)
    db.commit()
    return {"ok": True, "stage": stage}


def undo(eid: int, user: User, db: Session):
    e = _event(db, user, eid)
    if e.status != "auto":
        raise AppError(400, "this e-mail was not applied automatically")
    stage = mc.undo_auto(db, user.id, e)
    db.commit()
    return {"ok": True, "stage": stage}


def _archive(db: Session, user: User, events) -> dict:
    try:
        return mc.archive_in_gmail(db, user.id, events)
    except ms.MailError as e:
        raise AppError(400, str(e)) from e


def archive(eid: int, user: User, db: Session):
    e = _event(db, user, eid)
    r = _archive(db, user, [e])
    db.commit()
    return {"changed": r["archived"] + r["missing"]}


def dismiss(eid: int, user: User, db: Session):
    e = _event(db, user, eid)
    e.status = "dismissed"
    db.commit()
    return {"ok": True}


def bulk(body: Bulk, user: User, db: Session):
    if body.action not in ("accept", "dismiss", "delete", "archive"):
        raise AppError(400, "action must be accept, dismiss, delete or archive")
    if body.action == "archive":
        r = _archive(db, user, list(repo.events_by_id(db, user.id, body.ids)))
        db.commit()
        return {"changed": r["archived"] + r["missing"]}
    n = 0
    for e in repo.events_by_id(db, user.id, body.ids):
        if body.action == "accept":
            _accept(db, user, e)
        elif body.action == "dismiss":
            e.status = "dismissed"
        else:
            db.delete(e)
        n += 1
    db.commit()
    return {"changed": n}


def delete_events(user: User, db: Session):
    repo.delete_events(db, user.id)
    db.commit()


def gmail_connect(code: str, state: str, db: Session) -> str:
    """Finish Google's consent: store the mailbox and say, as a query string, how it went."""
    try:
        uid = uuid.UUID(gm.read_state(state))
        got = gm.exchange(code)
    except (ms.MailError, ValueError) as e:
        return f"gmail=error&reason={str(e)[:120]}"
    if not db.get(User, uid):
        return "gmail=error"
    a = repo.gmail_account(db, uid, got["email"])
    if not a:
        a = MailAccount(
            user_id=uid,
            provider="gmail",
            label=f"Gmail ({got['email']})",
            host="gmail.googleapis.com",
            port=443,
            username=got["email"],
            folder="INBOX",
            days_back=60,
        )
    a.secret_enc, a.last_error = seal(got["refresh_token"]), None
    db.add(a)
    db.commit()
    return "gmail=connected"


def event_message(eid: int, user: User, db: Session) -> dict:
    e = _event(db, user, eid)
    accounts = repo.gmail_accounts(db, user.id)
    if not accounts:
        raise AppError(409, "Connect Gmail in the Inbox to read this e-mail here.")
    error = None
    for a in sorted(accounts, key=lambda a: a.id != e.account_id):  # the mailbox it came from first
        try:
            msg = gm.read(unseal(a.secret_enc) or "", e.message_id)
        except ms.MailError as x:
            error = str(x)
            continue
        if msg:
            return {"subject": msg["subject"], "sender": msg["sender"], "date": msg["date"], "body": msg["body"]}
    if error:
        raise AppError(502, error)
    raise AppError(404, "This e-mail is no longer in your mailbox.")
