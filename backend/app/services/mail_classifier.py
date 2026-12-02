"""Find job-search e-mails, classify them, extract company/role/dates, and link them to the user's pipeline.

An AI model (any provider from llm_service) reads each message and returns the category, company, role and dates.
A cheap keyword pre-filter only decides which messages are worth sending to the model at all (it never classifies anything)."""

import datetime as dt
import re
import time

from sqlalchemy.orm import Session

from app.models import Job, MailEvent, UserJob
from app.repositories import jobs as jobs_repo
from app.repositories import mail as mail_repo
from app.repositories import pipeline as pipeline_repo
from app.repositories import tracking as tracking_repo

from . import gmail_service as gm
from . import llm_service as llm

CATEGORIES = ("application_received", "interview_invite", "assessment", "offer", "rejection", "recruiter_outreach")
STAGE_OF = {
    "application_received": "applied",
    "assessment": "assessment",
    "interview_invite": "interview",
    "offer": "offer",
    "rejection": "rejected",
}


def _R(p):
    return re.compile(p, re.I)


JOBISH = _R(
    r"applic|interview|position|vacanc|vacature|sollicit|recruit|candidate|kandidaat|career|hiring|offer|role\b|bewerbung|stelle|assess|challenge|assignment|take-?home|opdracht|aufgabe|opportunit|your profile|your cv|your resume|jobs?\b"
)
NOISE_SENDER = _R(
    r"(no-?reply@)?(newsletter|digest|marketing|promo|deals|noreply@(medium|linkedin|facebook|twitter|instagram|pinterest|quora)\.)"
)


def looks_job_related(mail: dict) -> bool:
    hay = f"{mail.get('subject', '')} {mail.get('body', '')[:1500]}"
    return bool(JOBISH.search(hay)) and not NOISE_SENDER.search(mail.get("sender_addr", "") or "")


SYSTEM = """You read one e-mail from a person's inbox and decide whether it is part of THEIR job search.
Answer with ONE JSON object and nothing else:
{"category": one of ["application_received","interview_invite","assessment","offer","rejection","recruiter_outreach","not_job_related"],
 "company": string or null, "role": string or null, "location": string or null,
 "event_date": interview/deadline date-time as written or ISO, or null,
 "summary": one short sentence (max 160 chars), "confidence": number 0..1}
Rules: rejection = they will not continue with the candidate. offer = a job offer or contract. interview_invite = asks to schedule or confirms an interview/call.
assessment = a test, coding challenge or take-home. application_received = automatic confirmation of an application. recruiter_outreach = someone approaches the candidate.
Newsletters, job-alert digests, marketing and anything not about the candidate's own applications are not_job_related. Never invent facts: use null when unknown."""


def classify(cfg: llm.Cfg, mail: dict) -> dict | None:
    user = f"From: {mail.get('sender', '')}\nSubject: {mail.get('subject', '')}\nDate: {mail.get('date')}\n\n{mail.get('body', '')[:3500]}"
    d = llm.complete_json(cfg, SYSTEM, user, max_tokens=400)
    cat = str(d.get("category", "")).strip()
    if cat not in CATEGORIES:
        return None

    def s(k, n):
        return (str(d[k]).strip()[:n] or None) if d.get(k) not in (None, "", "null") else None

    try:
        conf = max(0.0, min(1.0, float(d.get("confidence", 0.7))))
    except (TypeError, ValueError):
        conf = 0.7
    return dict(
        category=cat,
        company=s("company", 200),
        role=s("role", 250),
        location=s("location", 200),
        event_date=s("event_date", 80),
        summary=s("summary", 300),
        confidence=conf,
        classifier=cfg.label,
    )


def _norm(s: str | None) -> str:
    return re.sub(r"[^a-z0-9]+", "", (s or "").lower())


def _company_named(db: Session, name: str | None) -> int | None:
    """The employer's id by its name; when the mail uses a longer legal name ("SAP IT Business Systeme"), by its first words ("SAP")."""
    words = (name or "").split()
    for k in range(len(words), 0, -1):
        part = " ".join(words[:k])
        n = _norm(part)
        if len(n) < 3:
            break
        rows = mail_repo.companies_named_like(db, part[:40])
        if k < len(words):  # a shortened name must be the employer's whole name, not a word inside another name
            rows = [r for r in rows if _norm(r[1]) == n]
        best = sorted(rows, key=lambda r: (_norm(r[1]) != n, abs(len(_norm(r[1])) - len(n))))
        if best:
            return best[0][0]
    return None


def link(db: Session, user_id, res: dict, sender_addr: str = "") -> tuple[int | None, int | None]:
    """Find the company (by name, then by the sender's domain) and the user's pipeline job at that company (best title overlap)."""
    cid = _company_named(db, res.get("company"))
    if not cid and sender_addr and "@" in sender_addr:
        dom = sender_addr.split("@")[1].split(".")[-2] if sender_addr.count(".") else ""
        if len(dom) >= 4:
            r = mail_repo.company_by_domain(db, dom)
            cid = r or cid
    if not cid:
        return None, None
    jobs = pipeline_repo.jobs_at_company(db, user_id, cid)
    if not jobs:
        return cid, None
    want = _words(res.get("role"))
    if not want:
        return cid, (jobs[0][0] if len(jobs) == 1 else None)  # the e-mail names no role: only an unambiguous job
    best = max(jobs, key=lambda j: len(want & _words(j[1])))
    # words like "intern" are shared by unrelated roles; at least half of the telling words must match, or it is another application
    return cid, (best[0] if len(want & _words(best[1])) * 2 >= len(want) else None)


_GENERIC = {
    "intern",
    "internship",
    "internships",
    "junior",
    "senior",
    "student",
    "graduate",
    "trainee",
    "traineeship",
    "placement",
    "role",
    "position",
    "the",
    "and",
    "for",
    "with",
    "our",
}


def _words(s: str | None) -> set[str]:
    return set(re.findall(r"[a-z0-9+#]{2,}", (s or "").lower())) - _GENERIC


def add_applied_job(db: Session, user_id, ev: MailEvent) -> int | None:
    """You applied (or were answered) for a role the crawler never collected: keep it in the pipeline anyway. Stored as a closed entry, so it never shows up in search."""
    if ev.job_id or ev.category not in STAGE_OF or not (ev.company_id or ev.company):
        return ev.job_id
    if not _words(ev.role) and ev.category != "rejection":
        return (
            None  # a rejection is always kept, even when the mail names no role; other mails need one to be told apart
        )
    if not ev.company_id:
        ev.company_id = mail_repo.company_for_mail(db, ev.company)
    title = ev.role if _words(ev.role) else f"Application at {ev.company or 'this employer'}"
    url = f"email://{user_id}/{ev.company_id}/{_norm(title)}"
    j = jobs_repo.by_url(db, url)
    if not j:
        j = Job(company_id=ev.company_id, title=title, location=ev.location, url=url, source="email", status="expired")
        db.add(j)
        db.flush()
    ev.job_id = j.id
    return j.id


def process(
    db: Session,
    user_id,
    cfg: llm.Cfg,
    mails: list[dict],
    account_id: int | None = None,
    progress=None,
    auto_apply: float | None = None,
) -> dict:
    """Classify messages and store the extracted facts as MailEvents (new ones only). Returns counters."""
    if not cfg.configured:
        raise RuntimeError("Choose an AI model first: open the web app, Inbox, AI model.")
    stats = dict(scanned=0, skipped=0, found=0, duplicate=0, ai_failed=0, auto_applied=0)
    fails = 0
    known = mail_repo.known_message_ids(db, user_id)
    last = 0.0
    for m in mails:
        stats["scanned"] += 1
        if progress and time.monotonic() - last > 1.5:
            progress(**stats)
            last = time.monotonic()  # every few seconds, whatever happens to this message
        if m["message_id"] in known:
            stats["duplicate"] += 1
            continue
        if not looks_job_related(m):
            stats["skipped"] += 1
            continue
        try:
            res = classify(cfg, m)
            fails = 0
        except llm.LlmError as e:
            stats["ai_failed"] += 1
            stats["ai_error"] = str(e)[:200]
            fails += 1
            if e.kind == "config" or fails >= 5:
                db.commit()
                raise RuntimeError(
                    f"The AI model keeps failing: {e}"
                ) from e  # stop instead of burning through the whole mailbox
            continue
        if not res:
            stats["skipped"] += 1
            continue
        cid, jid = link(db, user_id, res, m.get("sender_addr", ""))
        ev = MailEvent(
            user_id=user_id,
            account_id=account_id,
            message_id=m["message_id"],
            sender=m.get("sender"),
            subject=m.get("subject"),
            received_at=m.get("date"),
            company_id=cid,
            job_id=jid,
            **res,
        )
        db.add(ev)
        known.add(m["message_id"])
        stats["found"] += 1
        if (
            auto_apply is not None
            and res["confidence"] >= auto_apply
            and res["category"] in STAGE_OF
            and (jid or res["category"] == "rejection" or _words(res.get("role")))
        ):  # high confidence: apply it, the user can undo
            db.flush()
            if not add_applied_job(db, user_id, ev):
                continue
            if apply_stage(db, user_id, ev):
                ev.status = "auto"
                stats["auto_applied"] += 1
        if stats["found"] % 10 == 0:
            db.commit()
    db.commit()
    return stats


def apply_stage(db: Session, user_id, ev: MailEvent, job_id: int | None = None) -> str | None:
    """Move the linked job in the user's pipeline according to the e-mail. Rejections/offers/interviews are never silently downgraded."""
    jid = job_id or ev.job_id
    stage = STAGE_OF.get(ev.category)
    if not jid or not stage:
        return None
    from . import tracking_service as ts

    uj = db.get(UserJob, (user_id, jid)) or UserJob(user_id=user_id, job_id=jid, stage=None)
    order = ["shortlisted", "applied", "screening", "assessment", "team_match", "interview", "final_round", "offer"]
    if uj.stage in order and stage in order and order.index(uj.stage) > order.index(stage):
        return uj.stage  # keep the further stage
    ts.log(
        db,
        user_id,
        jid,
        "email",
        ev.subject or "E-mail",
        ev.summary,
        at=ev.received_at,
        meta={"mail_event_id": ev.id, "category": ev.category},
    )
    ts.change_stage(db, user_id, jid, stage, source="email", uj=uj)
    db.flush()  # a second mail about the same job in this batch must find this row, not insert another
    return stage


def undo_auto(db: Session, user_id, ev: MailEvent) -> str | None:
    """Revert an automatically applied e-mail: put the job back where it was before that e-mail moved it. Returns the restored stage."""
    from . import tracking_service as ts

    ev.status = "new"
    if not ev.job_id:
        return None
    last = next(
        (e for e in tracking_repo.job_stage_changes(db, user_id, ev.job_id) if (e.meta or {}).get("source") == "email"),
        None,
    )
    uj = db.get(UserJob, (user_id, ev.job_id))
    if not last or not uj or uj.stage != (last.meta or {}).get("to"):
        return uj.stage if uj else None
    prev = (last.meta or {}).get("from")
    if prev:
        ts.change_stage(db, user_id, ev.job_id, prev, source="undo", uj=uj)
        return prev
    db.delete(uj)
    db.delete(last)
    return None


def archive_in_gmail(db: Session, user_id, events) -> dict:
    """Archive these e-mails in the mailbox they came from. Raises MailError when Gmail refuses (for example the old read-only permission)."""
    from app.core.secretbox import unseal

    accounts = {a.id: a for a in mail_repo.gmail_accounts(db, user_id)}
    if not accounts:
        raise gm.MailError("Connect Gmail in the Inbox to archive e-mails.")
    by_account: dict[int, list[MailEvent]] = {}
    for e in events:
        if not e.archived_at:
            by_account.setdefault(e.account_id if e.account_id in accounts else min(accounts), []).append(e)
    done = missing = 0
    for aid, evs in by_account.items():
        found = gm.archive(unseal(accounts[aid].secret_enc) or "", [e.message_id for e in evs])
        for e, ok in zip(evs, found, strict=True):
            e.archived_at = dt.datetime.now(dt.UTC)  # a message that is gone from the mailbox needs no archiving either
            done += ok
            missing += not ok
    return {"archived": done, "missing": missing}
