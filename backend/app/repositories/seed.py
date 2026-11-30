"""Reading the database for the seed files, and what is already there before importing them."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import Company, Job, JobSkill, Sponsor


def company_rows(db: Session, columns: list[str]):
    return db.execute(select(*[getattr(Company, c) for c in columns]).order_by(Company.name)).all()


def open_job_rows(db: Session):
    return db.execute(
        select(
            Company.name,
            Job.title,
            Job.location,
            Job.city,
            Job.url,
            Job.category,
            Job.domain,
            Job.job_type,
            Job.language,
            Job.remote,
            Job.posted_at,
            func.string_agg(JobSkill.skill, "|"),
        )
        .join(Job, Job.company_id == Company.id)
        .outerjoin(JobSkill, JobSkill.job_id == Job.id)
        .where(Job.status == "open")
        .group_by(Company.name, Job.id)
        .order_by(Company.name, Job.id)
    ).all()


def sponsor_rows(db: Session, columns: list[str]):
    return db.execute(select(*[getattr(Sponsor, c) for c in columns]).order_by(Sponsor.id)).all()


def company_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Company))


def sponsor_count(db: Session) -> int:
    return db.scalar(select(func.count()).select_from(Sponsor))


def company_names(db: Session) -> set[str]:
    return {n for (n,) in db.execute(select(Company.name))}


def company_ids(db: Session) -> dict[str, int]:
    return dict(db.execute(select(Company.name, Company.id)).all())


def job_urls(db: Session) -> set[str]:
    return {u for (u,) in db.execute(select(Job.url))}
