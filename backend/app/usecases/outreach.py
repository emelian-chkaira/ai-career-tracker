"""One company at a time: settings and CV, find its addresses, write, send, follow up, see replies."""

import datetime as dt
import re

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.core.secretbox import seal
from app.models import Company, Job, User
from app.repositories import mail as mail_repo
from app.repositories import outreach as repo
from app.schemas.outreach import ContactIn, DraftIn, FindIn, OutreachSettingsIn, SendIn
from app.services import ai_cfg
from app.services import llm_service as llm
from app.services.fit_service import get_cv
from app.services.mail_service import MailError
from app.services.outreach import finder, mailer, runs, sending, store, writer

MAX_CV = 5 * 1024 * 1024


def _company(db: Session, cid: int) -> Company:
    c = db.get(Company, cid)
    if not c:
        raise AppError(404, "company not found")
    return c


def contacts_out(record: dict | None, dead: set[str] = frozenset()) -> dict | None:
    if record is None:
        return None
    return {
        "found_at": record["found_at"],
        "domain": record.get("domain"),
        "emails": [address_out(e, e["email"] in dead) for e in record.get("emails", [])],
        "notes": record.get("notes", []),
        "links": record.get("links", []),
    }


def address_out(e: dict, dead: bool = False) -> dict:
    return {
        "email": e["email"],
        "kind": e.get("kind") or finder.kind(e["email"]),
        "source": e.get("source") or "",
        "name": e.get("name") or "",
        "note": e.get("note") or "",
        "where": e.get("where") or "",
        "own_domain": bool(e.get("own_domain")),
        "check": e.get("check") or "",
        "dead": bool(e.get("dead", dead)),
    }


# ------------------------------------------------------------------ settings and CV
def status(db: Session, user: User) -> dict:
    d = store.load(user.id)
    s = d["settings"]
    cfg = ai_cfg.cfg_of(db, user, "tailoring")
    cv = repo.cv_info(db, user.id)
    return {
        "gmail": [a.username for a in mail_repo.gmail_accounts(db, user.id) if a.secret_enc],
        "ai": cfg.configured,
        "ai_external": cfg.external,
        "has_cv_profile": get_cv(db, user) is not None,
        "cv_file": {"name": cv[0], "size": cv[1]} if cv else None,
        "sent_today": store.sent_today(d),
        "daily_cap": s["daily_cap"],
        "signature": s["signature"],
        "hunter": bool(s.get("hunter_key_enc")),
        "web": bool(s.get("tavily_key_enc")),
        "checker": bool(s.get("zerobounce_key_enc")),
        "follow_ups_due": sum(1 for m in d["messages"] if sending.view(m)["follow_up_due"]),
    }


def put_settings(body: OutreachSettingsIn, user: User) -> dict:
    with store.edit(user.id) as d:
        s = d["settings"]
        if body.daily_cap is not None:
            s["daily_cap"] = body.daily_cap
        if body.signature is not None:
            s["signature"] = body.signature.strip()
        for service in ("hunter", "tavily", "zerobounce"):
            value = getattr(body, f"{service}_key")
            if value is not None:
                s[f"{service}_key_enc"] = seal(value.strip()) if value.strip() else None
    return {"ok": True}


def put_cv(data: bytes, name: str, user: User) -> dict:
    if len(data) > MAX_CV:
        raise AppError(413, "The PDF is larger than 5 MB.")
    if not data.startswith(b"%PDF"):
        raise AppError(400, "That file is not a PDF.")
    clean = re.sub(r"[^\w.\- ]", "", name)[:80].strip() or "CV.pdf"
    store.set_cv(user.id, clean if clean.lower().endswith(".pdf") else clean + ".pdf", data)
    return {"ok": True, "size": len(data)}


def delete_cv(user: User) -> None:
    store.set_cv(user.id, None, None)


# ------------------------------------------------------------------ companies and addresses
def _contact_state(d: dict) -> dict[int, dict]:
    state: dict[int, dict] = {}

    def of(cid) -> dict:
        return state.setdefault(int(cid), {"sent": 0, "drafts": 0, "replied": False, "last": None, "found": 0})

    for m in d["messages"]:
        s = of(m["company_id"])
        s["sent" if m["status"] == "sent" else "drafts"] += 1
        s["replied"] = s["replied"] or bool(m.get("replied"))
        s["last"] = max(filter(None, [s["last"], m.get("sent_at") or m.get("created_at")]), default=None)
    for cid, record in d["contacts"].items():
        of(cid)["found"] = len(record.get("emails", []))
    return state


def companies(q: str, db: Session, user: User) -> list[dict]:
    """Companies by name; without a name, the ones already looked at, the latest contact first."""
    state = _contact_state(store.load(user.id))
    q = q.strip()[:80]
    if not q and not state:
        return []
    rows = [r | {"outreach": state.get(r["id"])} for r in repo.companies_with_counts(db, q, list(state))]
    if not q:
        rows.sort(key=lambda r: (r["outreach"] or {}).get("last") or "", reverse=True)
    return rows


def company(cid: int, db: Session, user: User) -> dict:
    c = _company(db, cid)
    d = store.load(user.id)
    return {
        "id": c.id,
        "name": c.name,
        "city": c.city,
        "country": c.country,
        "website": c.website,
        "careers_url": c.careers_url,
        "description": (c.description or "")[:600],
        "jobs": repo.open_jobs_of(db, cid),
        "contacts": contacts_out(d["contacts"].get(str(cid))),
        "messages": [sending.view(m) for m in reversed(d["messages"]) if int(m["company_id"]) == cid],
    }


def find(cid: int, body: FindIn, db: Session, user: User) -> dict:
    c = _company(db, cid)
    hunter = store.key(user.id, "hunter") if body.hunter else None
    if body.hunter and not hunter:
        raise AppError(400, "Add your Hunter.io key in Settings, Integrations first.")
    found = finder.find(db, user.id, c, hunter, store.key(user.id, "tavily"))
    return contacts_out(runs.save_contacts(user.id, cid, found, hunted=bool(hunter)))


def add_contact(cid: int, body: ContactIn, db: Session, user: User) -> dict:
    """An address the user found themself (LinkedIn, an event, a friend)."""
    c = _company(db, cid)
    email = body.email.strip().lower()
    if not sending.EMAIL_OK.match(email):
        raise AppError(400, "That is not an e-mail address.")
    domain = finder.base_domain(c.website) or finder.base_domain(c.careers_url)
    with store.edit(user.id) as d:
        record = d["contacts"].setdefault(
            str(cid), {"found_at": store.now(), "domain": domain, "emails": [], "notes": [], "links": []}
        )
        record["emails"] = [x for x in record["emails"] if x["email"] != email]
        record["emails"].insert(
            0,
            {
                "email": email,
                "name": body.name,
                "note": body.note,
                "source": "added by you",
                "where": "",
                "kind": finder.kind(email),
                "own_domain": finder.matches(email, domain),
                "check": "",
            },
        )
    return contacts_out(record)


# ------------------------------------------------------------------ writing and sending
def draft(body: DraftIn, db: Session, user: User) -> dict:
    c = _company(db, body.company_id)
    cv = get_cv(db, user)
    if not cv:
        raise AppError(400, "Add your CV in CV Studio first: the e-mail is written from it.")
    job = db.get(Job, body.job_id) if body.job_id else None
    if job and job.company_id != c.id:
        raise AppError(400, "That job is at another company.")
    cfg = ai_cfg.cfg_of(db, user, "tailoring")
    if not cfg.configured:
        if body.follow_up_of:
            raise AppError(400, "Choose an AI model first (Settings, AI model).")
        return writer.template(cv, user, c, job, body.to_name)
    cfg = ai_cfg.require(db, user, body.consent, "Your CV and the company details", task="tailoring")
    try:
        if body.follow_up_of:
            orig = next((m for m in store.load(user.id)["messages"] if m["id"] == body.follow_up_of), None)
            if not orig:
                raise AppError(404, "original e-mail not found")
            return writer.follow_up(cfg, cv, orig["subject"], orig["body"], body.notes, body.language)
        return writer.write(cfg, cv, c, job, body.to_name, body.notes, body.language)
    except llm.LlmError as e:
        raise ai_cfg.http_error(e, "Writing the e-mail") from e


def send(body: SendIn, db: Session, user: User) -> dict:
    if body.job_id:
        job = db.get(Job, body.job_id)
        if not job or job.company_id != body.company_id:
            raise AppError(400, "That job is at another company.")
    return sending.send(db, user, body)


def messages(user: User) -> list[dict]:
    return [sending.view(m) for m in reversed(store.load(user.id)["messages"])]


def forget(message_id: str, user: User) -> None:
    """Removes it from this list only; Gmail keeps the e-mail."""
    with store.edit(user.id) as d:
        d["messages"] = [m for m in d["messages"] if m["id"] != message_id]


def check_replies(db: Session, user: User) -> dict:
    """For every e-mail of the last 60 days with no personal answer yet: its Gmail thread and the company's later e-mails."""
    address, token = sending.gmail_account(db, user)
    since = dt.datetime.now(dt.UTC) - dt.timedelta(days=60)
    todo = [
        m
        for m in store.load(user.id)["messages"]
        if m["status"] == "sent"
        and m.get("thread_id")
        and not m.get("replied")
        and (t := store.parse(m.get("sent_at")))
        and t > since
    ][:60]
    found, errors = {}, 0
    for m in todo:
        try:
            found[m["id"]] = mailer.answers(token, m["thread_id"], m["to"], store.parse(m["sent_at"]), address)
        except MailError:
            errors += 1
    with store.edit(user.id) as d:
        for m in d["messages"]:
            if m["id"] in found:
                m["answers"] = found[m["id"]]
                m["replied"] = any(a["kind"] == "reply" for a in m["answers"])
                m["checked_at"] = store.now()
    kinds = [{a["kind"] for a in answers} for answers in found.values()]
    return {
        "checked": len(found),
        "replied": sum("reply" in k for k in kinds),
        "automatic": sum("auto" in k and "reply" not in k for k in kinds),
        "bounced": sum("bounce" in k and "reply" not in k for k in kinds),
        "errors": errors,
    }


def export(user: User) -> dict:
    """The user's Outreach data for the account download. Service keys are left out."""
    d = store.load(user.id)
    saved = store.cv(user.id)
    return {
        "settings": {k: v for k, v in d["settings"].items() if not k.endswith("_enc")},
        "cv_file": saved[0] if saved else None,
        "template": d.get("template"),
        "filters": d.get("filters"),
        "contacts": d["contacts"],
        "messages": d["messages"],
        "company_list": d.get("batch", {}).get("ids", []),
    }
