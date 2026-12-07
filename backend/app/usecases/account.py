"""What the /account endpoints do. No web framework here: routes call these."""

import datetime as dt

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import (
    JobChatMessage,
    JobEvent,
    JobScore,
    JobTask,
    MailAccount,
    MailEvent,
    Notification,
    SavedSearch,
    User,
    UserAiSettings,
    UserJob,
)
from app.repositories import users as repo
from app.schemas.account import DeleteIn
from app.services import fit_service as fs
from app.usecases import outreach


def iso(v):
    return v.isoformat() if isinstance(v, (dt.datetime, dt.date)) else v


def row(r, cols):
    return {c: iso(getattr(r, c)) for c in cols}


def sessions(db: Session, user: User):
    """Signed-in devices: one entry per refresh-token family."""
    fam: dict = {}
    for t in repo.active_tokens(db, user.id):
        f = fam.setdefault(
            str(t.family),
            {"id": str(t.family), "started": t.created_at, "last_active": t.created_at, "expires_at": t.expires_at},
        )
        f["last_active"] = max(f["last_active"], t.created_at)
        f["expires_at"] = max(f["expires_at"], t.expires_at)
    return sorted(fam.values(), key=lambda f: f["last_active"], reverse=True)


def end_session(family: str, db: Session, user: User):
    repo.revoke_tokens(db, user.id, family)
    db.commit()


def export(db: Session, user: User) -> dict:
    def q(m):
        return repo.owned_rows(db, m, user.id)

    ai = db.get(UserAiSettings, user.id)
    data = {
        "exported_at": dt.datetime.now(dt.UTC).isoformat(),
        "account": {
            "email": user.email,
            "name": user.name,
            "created_at": iso(user.created_at),
            "profile": user.profile,
        },
        "cv": fs.get_cv(db, user),
        "cv_draft": fs.get_draft(db, user),
        "ai_settings": {
            "provider": ai.provider,
            "model": ai.model,
            "base_url": ai.base_url,
            "task_models": ai.task_models,
            "style": ai.style,
        }
        if ai
        else None,
        "pipeline": [
            row(
                r,
                (
                    "job_id",
                    "stage",
                    "notes",
                    "applied_at",
                    "follow_up_at",
                    "follow_up_note",
                    "contact",
                    "offer_details",
                ),
            )
            for r in q(UserJob)
        ],
        "timeline": [row(r, ("job_id", "kind", "title", "body", "at", "meta")) for r in q(JobEvent)],
        "tasks": [row(r, ("job_id", "title", "due_at", "done_at")) for r in q(JobTask)],
        "saved_searches": [row(r, ("name", "params", "alert_frequency")) for r in q(SavedSearch)],
        "ai_scores": [
            row(r, ("job_id", "score", "verdict", "reason", "strengths", "gaps", "flags")) for r in q(JobScore)
        ],
        "assistant_messages": [row(r, ("job_id", "role", "content", "at")) for r in q(JobChatMessage)],
        "mail_events": [
            row(r, ("subject", "sender", "received_at", "category", "company", "role", "summary", "status"))
            for r in q(MailEvent)
        ],
        "mail_accounts": [row(r, ("label", "username", "days_back", "last_sync_at")) for r in q(MailAccount)],
        "notifications": [row(r, ("kind", "title", "body", "created_at")) for r in q(Notification)],
        "outreach": outreach.export(user),
    }
    return data


def delete_account(body: DeleteIn, db: Session, user: User):
    if body.confirm_email.strip().lower() != user.email.lower():
        raise AppError(400, "type your e-mail address exactly to confirm")
    repo.delete_user(db, user.id)
    db.commit()


def end_all(db: Session, user: User):
    repo.revoke_tokens(db, user.id)
    db.commit()
