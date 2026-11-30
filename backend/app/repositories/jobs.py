"""Read queries about job postings: one posting, filter counts and type-ahead."""

from sqlalchemy import select, text
from sqlalchemy.orm import Session, selectinload

from app.models import Company, Job


def with_details(db: Session, job_id: int) -> Job | None:
    return db.scalar(select(Job).where(Job.id == job_id).options(selectinload(Job.company), selectinload(Job.skills)))


def open_by_sector(db: Session) -> dict:
    return dict(db.execute(text("SELECT sector, count(*) FROM jobs WHERE status='open' GROUP BY 1")).all())


def open_by_country(db: Session) -> dict:
    return dict(
        db.execute(text("SELECT cc, count(*) FROM jobs, unnest(countries) cc WHERE status='open' GROUP BY 1")).all()
    )


def open_by_work_mode(db: Session) -> dict:
    return dict(db.execute(text("SELECT work_mode, count(*) FROM jobs WHERE status='open' GROUP BY 1")).all())


def open_in_countries(db: Session, codes: list[str]) -> int:
    return db.execute(
        text("SELECT count(*) FROM jobs WHERE status='open' AND countries && CAST(:cs AS varchar[])"), {"cs": codes}
    ).scalar()


def skills_starting(db: Session, prefix: str) -> list[str]:
    return (
        db.execute(
            text("SELECT skill FROM job_skills WHERE skill LIKE :l GROUP BY skill ORDER BY count(*) DESC LIMIT 6"),
            {"l": prefix + "%"},
        )
        .scalars()
        .all()
    )


def companies_starting(db: Session, prefix: str) -> list[str]:
    """Company names where any word starts with the prefix."""
    return (
        db.execute(
            text("SELECT name FROM companies WHERE lower(name) LIKE :l OR lower(name) LIKE :l2 ORDER BY name LIMIT 6"),
            {"l": prefix + "%", "l2": "% " + prefix + "%"},
        )
        .scalars()
        .all()
    )


def titles_containing_word(db: Session, prefix: str) -> list[str]:
    return (
        db.execute(
            text(
                "SELECT title FROM jobs WHERE status='open' AND lower(title) LIKE :l2 GROUP BY title ORDER BY count(*) DESC LIMIT 6"
            ),
            {"l2": "%" + prefix + "%"},
        )
        .scalars()
        .all()
    )


def with_company(db: Session, job_id: int) -> Job | None:
    return db.scalar(select(Job).where(Job.id == job_id).options(selectinload(Job.company)))


def by_url(db: Session, url: str) -> Job | None:
    return db.scalar(select(Job).where(Job.url == url))


def by_ids(db: Session, ids: list[int]):
    return db.scalars(select(Job).where(Job.id.in_(ids)))


def by_ids_with_company(db: Session, ids: list[int]):
    return db.scalars(select(Job).where(Job.id.in_(ids)).options(selectinload(Job.company)))


def by_ids_with_details(db: Session, ids: list[int]):
    return db.scalars(select(Job).where(Job.id.in_(ids)).options(selectinload(Job.company), selectinload(Job.skills)))


def first_seen_after(db: Session, ids: list[int], since) -> list[int]:
    """Which of these jobs are newer than `since`, newest first."""
    return (
        db.execute(
            text("SELECT id FROM jobs WHERE id = ANY(:ids) AND first_seen > :since ORDER BY first_seen DESC"),
            {"ids": ids, "since": since},
        )
        .scalars()
        .all()
    )


def headlines(db: Session, ids: list[int], tsquery: str) -> dict[int, str]:
    """The part of each description that matches, with the matched words in <mark>."""
    rows = db.execute(
        text(
            "SELECT id, ts_headline('english', left(coalesce(description,''), 4000), websearch_to_tsquery('english', :q), "
            "'MaxWords=32,MinWords=14,StartSel=<mark>,StopSel=</mark>,ShortWord=2') FROM jobs WHERE id = ANY(:ids)"
        ),
        {"q": tsquery, "ids": ids},
    ).all()
    return {r[0]: r[1] for r in rows}


def without_embedding(db: Session, batch: int):
    """(Job, company name) pairs still to be embedded."""
    return db.execute(
        select(Job, Company.name).join(Company).where(Job.embedding.is_(None)).order_by(Job.id).limit(batch)
    ).all()
