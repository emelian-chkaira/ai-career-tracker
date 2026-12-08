"""Send one e-mail (or save it as a Gmail draft) with the rules that protect the user: a daily limit, no second e-mail to an
address within 30 days, and no unfilled [bracket]."""

import datetime as dt
import re
import uuid

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.secretbox import unseal
from app.models import Company, JobEvent, User
from app.repositories import mail as mail_repo
from app.schemas.outreach import SendIn
from app.services.mail_service import MailError

from . import mailer, store

EMAIL_OK = re.compile(r"^[^@\s,;<>]+@[^@\s,;<>]+\.[A-Za-z]{2,24}$")
FOLLOW_UP_AFTER = dt.timedelta(days=7)
SAME_ADDRESS_GAP = dt.timedelta(days=30)


def view(m: dict) -> dict:
    sent = store.parse(m.get("sent_at"))
    due = (
        m.get("status") == "sent"
        and not m.get("replied")
        and not m.get("followed_up")
        and not any(a["kind"] == "bounce" for a in m.get("answers", []))
        and sent is not None
        and dt.datetime.now(dt.UTC) - sent >= FOLLOW_UP_AFTER
    )
    return {
        "id": m["id"],
        "company_id": int(m["company_id"]),
        "company": m["company"],
        "job_id": m.get("job_id"),
        "to": m["to"],
        "to_name": m.get("to_name") or "",
        "from": m.get("from") or "",
        "subject": m["subject"],
        "body": m["body"],
        "status": m["status"],
        "attached_cv": bool(m.get("attached_cv")),
        "created_at": m["created_at"],
        "sent_at": m.get("sent_at"),
        "follow_up_of": m.get("follow_up_of"),
        "replied": bool(m.get("replied")),
        "followed_up": bool(m.get("followed_up")),
        "follow_up_due": due,
        "answers": m.get("answers", []),
    }


def gmail_account(db: Session, user: User) -> tuple[str, str]:
    """-> (address, refresh token) of the connected Gmail."""
    for a in mail_repo.gmail_accounts(db, user.id):
        token = unseal(a.secret_enc)
        if token:
            return a.username, token
    raise AppError(400, "Connect Gmail first (Settings, Integrations).")


def send(db: Session, user: User, body: SendIn) -> dict:
    company = db.get(Company, body.company_id)
    if not company:
        raise AppError(404, "company not found")
    to = body.to.strip().lower()
    if not EMAIL_OK.match(to):
        raise AppError(400, "That is not an e-mail address.")
    if re.search(r"\[[^\]]{2,120}\]", body.body + body.subject):
        raise AppError(400, "The e-mail still has a [bracket] to fill in.")
    d = store.load(user.id)
    orig = next((m for m in d["messages"] if m["id"] == body.follow_up_of), None) if body.follow_up_of else None
    if body.follow_up_of and not orig:
        raise AppError(404, "original e-mail not found")
    if body.mode == "send":
        cap = d["settings"]["daily_cap"]
        if store.sent_today(d) >= cap:
            raise AppError(429, f"You reached your limit of {cap} e-mails today. Save it as a draft or send tomorrow.")
        recent = [
            m
            for m in d["messages"]
            if m["to"] == to
            and m["status"] == "sent"
            and (t := store.parse(m.get("sent_at")))
            and dt.datetime.now(dt.UTC) - t < SAME_ADDRESS_GAP
        ]
        if recent and not orig and not body.force:
            when = recent[-1]["sent_at"][:10]
            raise AppError(409, f"You e-mailed {to} on {when}. Send a follow-up instead, or confirm to send anyway.")
    address, token = gmail_account(db, user)
    text = body.body.rstrip()
    signature = d["settings"]["signature"]
    if signature and signature not in text:
        text += "\n\n" + signature
    attachment = None
    if body.attach_cv and not orig:
        attachment = store.cv(user.id)
        if not attachment:
            raise AppError(400, "Upload the CV PDF to attach first, or untick 'Attach CV'.")
    msg = mailer.build(
        address,
        user.name or "",
        to,
        body.subject.strip(),
        text,
        attachment,
        orig.get("header_id") if orig else None,
    )
    thread = orig.get("thread_id") if orig else None
    try:
        r = mailer.send(token, msg, thread) if body.mode == "send" else mailer.draft(token, msg, thread)
    except MailError as e:
        raise AppError(502, str(e)) from e
    record = {
        "id": uuid.uuid4().hex[:12],
        "company_id": company.id,
        "company": company.name,
        "job_id": body.job_id,
        "to": to,
        "to_name": body.to_name,
        "from": address,
        "subject": body.subject.strip(),
        "body": text,
        "status": "sent" if body.mode == "send" else "draft",
        "gmail_id": r.get("id"),
        "thread_id": r.get("threadId"),
        "draft_id": r.get("draft_id"),
        "header_id": r.get("header_id"),
        "attached_cv": bool(attachment),
        "created_at": store.now(),
        "sent_at": store.now() if body.mode == "send" else None,
        "follow_up_of": body.follow_up_of,
        "replied": False,
    }
    with store.edit(user.id) as d:
        d["messages"].append(record)
        for m in d["messages"]:
            if orig and m["id"] == orig["id"]:
                m["followed_up"] = True
    if body.job_id and body.mode == "send":  # the job's timeline in the pipeline shows it
        db.add(JobEvent(user_id=user.id, job_id=body.job_id, kind="email", title=f"You wrote to {to}"[:200], meta={}))
        db.commit()
    return view(record)
