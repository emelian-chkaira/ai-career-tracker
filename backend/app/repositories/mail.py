"""Connected mailboxes, the facts extracted from job e-mails, and the background syncs that find them."""

import uuid

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.models import Company, Job, MailAccount, MailEvent, Task

_NEWEST = MailEvent.received_at.desc().nullslast(), MailEvent.id.desc()


# ------------------------------------------------------------------ mailboxes
def accounts(db: Session, user_id: uuid.UUID):
    return db.scalars(select(MailAccount).where(MailAccount.user_id == user_id).order_by(MailAccount.id))


def account(db: Session, user_id: uuid.UUID, account_id: int) -> MailAccount | None:
    a = db.get(MailAccount, account_id)
    return a if a and a.user_id == user_id else None


def gmail_accounts(db: Session, user_id: uuid.UUID):
    return db.scalars(select(MailAccount).where(MailAccount.user_id == user_id, MailAccount.provider == "gmail")).all()


def gmail_account(db: Session, user_id: uuid.UUID, address: str) -> MailAccount | None:
    return db.scalar(
        select(MailAccount).where(
            MailAccount.user_id == user_id, MailAccount.provider == "gmail", MailAccount.username == address
        )
    )


# ------------------------------------------------------------------ extracted e-mails
def event(db: Session, user_id: uuid.UUID, event_id: int) -> MailEvent | None:
    e = db.get(MailEvent, event_id)
    return e if e and e.user_id == user_id else None


def events(
    db: Session,
    user_id: uuid.UUID,
    status: str | None = None,
    category: str | None = None,
    text: str | None = None,
    job_id: int | None = None,
    limit: int = 500,
):
    where = [MailEvent.user_id == user_id]
    if status:
        where.append(MailEvent.status == status)
    if category:
        where.append(MailEvent.category == category)
    if job_id:
        where.append(MailEvent.job_id == job_id)
    if text:
        like = f"%{text}%"
        where.append(MailEvent.company.ilike(like) | MailEvent.role.ilike(like) | MailEvent.subject.ilike(like))
    return db.scalars(select(MailEvent).where(*where).order_by(*_NEWEST).limit(limit)).all()


def events_by_id(db: Session, user_id: uuid.UUID, ids: list[int]):
    return db.scalars(select(MailEvent).where(MailEvent.user_id == user_id, MailEvent.id.in_(ids)))


def events_for_jobs(db: Session, user_id: uuid.UUID, job_ids: list[int]):
    """E-mails linked to these jobs, dismissed ones left out, newest first."""
    return db.scalars(
        select(MailEvent)
        .where(MailEvent.user_id == user_id, MailEvent.job_id.in_(job_ids), MailEvent.status != "dismissed")
        .order_by(*_NEWEST)
    )


def counts_by(db: Session, user_id: uuid.UUID, field: str) -> dict:
    """How many e-mails per `category` or per `status`."""
    column = getattr(MailEvent, field)
    return {
        k: n for k, n in db.execute(select(column, func.count()).where(MailEvent.user_id == user_id).group_by(column))
    }


def job_titles(db: Session, ids: list[int]) -> dict:
    return {j.id: {"id": j.id, "title": j.title} for j in db.scalars(select(Job).where(Job.id.in_(ids)))}


def company_names(db: Session, ids: list[int]) -> dict:
    return {c.id: c.name for c in db.scalars(select(Company).where(Company.id.in_(ids)))}


def delete_events(db: Session, user_id: uuid.UUID) -> None:
    db.execute(delete(MailEvent).where(MailEvent.user_id == user_id))


# ------------------------------------------------------------------ syncs
def syncs(db: Session, user_id: uuid.UUID, limit: int = 20):
    return db.scalars(
        select(Task)
        .where(Task.kind == "mail_sync", Task.payload["user_id"].astext == str(user_id))
        .order_by(Task.id.desc())
        .limit(limit)
    ).all()


def sync(db: Session, user_id: uuid.UUID, task_id: int) -> Task | None:
    t = db.get(Task, task_id)
    return t if t and t.kind == "mail_sync" and (t.payload or {}).get("user_id") == str(user_id) else None


def recent_for_job(db: Session, user_id: uuid.UUID, job_id: int, limit: int = 6):
    return db.scalars(
        select(MailEvent)
        .where(MailEvent.user_id == user_id, MailEvent.job_id == job_id)
        .order_by(MailEvent.received_at.desc())
        .limit(limit)
    ).all()


def known_message_ids(db: Session, user_id: uuid.UUID) -> set[str]:
    return {r[0] for r in db.execute(select(MailEvent.message_id).where(MailEvent.user_id == user_id))}


# ------------------------------------------------------------------ matching an e-mail to an employer
def companies_named_like(db: Session, name: str):
    """(id, name) of employers whose name contains `name`."""
    return db.execute(select(Company.id, Company.name).where(Company.name.ilike(f"%{name}%")).limit(25)).all()


def company_by_domain(db: Session, domain: str) -> int | None:
    return db.scalar(select(Company.id).where(Company.website.ilike(f"%{domain}%")).limit(1))


def company_for_mail(db: Session, name: str) -> int:
    """The employer a mail names, created (without website, so never crawled) when the directory does not have it."""
    name = name.strip()[:255]
    c = db.scalar(select(Company).where(Company.name == name))
    if not c:
        c = Company(name=name, source="email")
        db.add(c)
        db.flush()
    return c.id


def auto_applied_not_archived(db: Session, user_id: uuid.UUID):
    """E-mails that moved the pipeline by themselves and are still in the Gmail inbox."""
    return db.scalars(
        select(MailEvent).where(
            MailEvent.user_id == user_id, MailEvent.status == "auto", MailEvent.archived_at.is_(None)
        )
    ).all()
