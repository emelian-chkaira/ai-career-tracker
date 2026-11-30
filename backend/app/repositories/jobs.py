"""Read queries about job postings: one posting, filter counts and type-ahead."""
from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.models import Job


def with_details(db: Session, job_id: int) -> Job | None:
    return db.scalar(select(Job).where(Job.id == job_id).options(selectinload(Job.company), selectinload(Job.skills)))


def open_by_sector(db: Session) -> dict:
    return dict(db.execute(text("SELECT sector, count(*) FROM jobs WHERE status='open' GROUP BY 1")).all())


def open_by_country(db: Session) -> dict:
    return dict(db.execute(text("SELECT cc, count(*) FROM jobs, unnest(countries) cc WHERE status='open' GROUP BY 1")).all())


def open_by_work_mode(db: Session) -> dict:
    return dict(db.execute(text("SELECT work_mode, count(*) FROM jobs WHERE status='open' GROUP BY 1")).all())


def open_in_countries(db: Session, codes: list[str]) -> int:
    return db.execute(text("SELECT count(*) FROM jobs WHERE status='open' AND countries && CAST(:cs AS varchar[])"), {"cs": codes}).scalar()


def skills_starting(db: Session, prefix: str) -> list[str]:
    return db.execute(text("SELECT skill FROM job_skills WHERE skill LIKE :l GROUP BY skill ORDER BY count(*) DESC LIMIT 6"),
                      {"l": prefix + "%"}).scalars().all()


def companies_starting(db: Session, prefix: str) -> list[str]:
    """Company names where any word starts with the prefix."""
    return db.execute(text("SELECT name FROM companies WHERE lower(name) LIKE :l OR lower(name) LIKE :l2 ORDER BY name LIMIT 6"),
                      {"l": prefix + "%", "l2": "% " + prefix + "%"}).scalars().all()


def titles_containing_word(db: Session, prefix: str) -> list[str]:
    return db.execute(text("SELECT title FROM jobs WHERE status='open' AND lower(title) LIKE :l2 GROUP BY title ORDER BY count(*) DESC LIMIT 6"),
                      {"l2": "%" + prefix + "%"}).scalars().all()


def with_company(db: Session, job_id: int) -> Job | None:
    return db.scalar(select(Job).where(Job.id == job_id).options(selectinload(Job.company)))
