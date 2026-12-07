"""What the crawler reads and writes: employers to visit and the postings already stored for them."""

from sqlalchemy import exists, func, select, text
from sqlalchemy.orm import Session

from app.models import Company, Job

_STUDENT_TYPES = ("internship", "traineeship")
_READABLE = (Company.website.is_not(None)) | (Company.ats_slug.is_not(None))
# an employer never visited is tried once even without a website: the scan looks the website up (and then reads the career page)
_NEVER_TRIED = Company.last_scan.is_(None)
_NOT_BOARD = Company.ats.is_(None) | ~Company.ats.like(
    "board:%"
)  # board-level sources are scanned per board, never per company


# ------------------------------------------------------------------ finding employers
def all_companies(db: Session):
    return db.scalars(select(Company))


def company_by_name(db: Session, name: str) -> Company | None:
    return db.scalar(select(Company).where(Company.name == name))


def companies_starting_with(db: Session, first_word: str):
    return db.scalars(select(Company).where(Company.name.ilike(f"{first_word}%")).limit(50))


def company_exists(db: Session, name: str) -> bool:
    return bool(db.scalar(select(Company.id).where(Company.name == name)))


def company_ids_named_like(db: Session, word: str) -> list[int]:
    return list(db.scalars(select(Company.id).where(Company.name.ilike(f"%{word}%"))))


def known_job_systems(db: Session) -> set[tuple]:
    return {(c.ats, c.ats_slug) for c in db.scalars(select(Company).where(Company.ats_slug.is_not(None)))}


def company_names_lower(db: Session) -> set[str]:
    return {n.lower() for n in db.scalars(select(Company.name))}


# ------------------------------------------------------------------ which employers to read
def readable_ids(db: Session, unscanned: bool = False, due_before=None) -> list[int]:
    q = select(Company.id).where((_READABLE | _NEVER_TRIED) if unscanned else _READABLE, _NOT_BOARD)
    if unscanned:
        q = q.where(_NEVER_TRIED)
    if due_before is not None:
        q = q.where(Company.next_scan.is_(None) | (Company.next_scan <= due_before))
    return list(db.scalars(q))


def ids_with_job_system(db: Session, ids: list[int]) -> set[int]:
    return set(db.scalars(select(Company.id).where(Company.id.in_(ids), Company.ats_slug.is_not(None))))


def ids_missing_logo_or_text(db: Session) -> list[int]:
    return list(
        db.scalars(
            select(Company.id).where(
                Company.website.is_not(None), (Company.logo.is_(None)) | (Company.description.is_(None))
            )
        )
    )


def ids_least_recently_read(db: Session, limit: int = 2000) -> list[int]:
    return list(db.scalars(select(Company.id).order_by(Company.last_scan.asc().nullsfirst()).limit(limit)))


def last_scans(db: Session):
    return db.execute(select(Company.id, Company.last_scan))


def ids_for_student_pages(db: Session) -> list[int]:
    """Employers with a website, the ones with open jobs first."""
    return list(
        db.execute(
            select(Company.id)
            .where(Company.website.is_not(None), ~Company.ats.like("board:%") | Company.ats.is_(None))
            .order_by(Company.id.in_(select(Job.company_id).where(Job.status == "open")).desc(), Company.id)
        ).scalars()
    )


def due_ids(db: Session, now, skip: list[int], fresh_limit: int, total: int) -> list[int]:
    """Employers whose next visit has come. Up to `fresh_limit` never-read ones first (new countries fill fast), then those with open jobs."""
    has_open = exists().where(Job.company_id == Company.id, Job.status == "open")
    due = (Company.next_scan.is_(None)) | (Company.next_scan <= now)
    q = select(Company.id).where(_READABLE, _NOT_BOARD, due)
    never = select(Company.id).where(_NEVER_TRIED, _NOT_BOARD, due)
    if skip:
        q = q.where(Company.id.not_in(skip))
        never = never.where(Company.id.not_in(skip))
    fresh = list(db.scalars(never.order_by(Company.id.desc()).limit(fresh_limit)))
    rest = list(
        db.scalars(
            q.where(Company.id.not_in(fresh or [-1]))
            .order_by(has_open.desc(), Company.ats_slug.is_(None), Company.next_scan.asc().nullsfirst())
            .limit(total - len(fresh))
        )
    )
    return fresh + rest


def claim(db: Session, ids: list[int], minutes: int) -> set[int]:
    """Push the next visit back for the ones still due and not claimed by another worker; returns those."""
    return set(
        db.scalars(
            text("""UPDATE companies SET next_scan = now() + make_interval(mins => :m) WHERE id IN (
        SELECT id FROM companies WHERE id = ANY(:ids) AND (next_scan IS NULL OR next_scan <= now()) FOR UPDATE SKIP LOCKED) RETURNING id"""),
            {"ids": ids, "m": minutes},
        )
    )


# ------------------------------------------------------------------ postings of one employer
def open_jobs_of(db: Session, company_id: int):
    return db.scalars(select(Job).where(Job.company_id == company_id, Job.status == "open"))


def jobs_of(db: Session, company_id: int):
    return db.scalars(select(Job).where(Job.company_id == company_id))


def job_urls(db: Session, company_id: int) -> set[str]:
    return set(db.scalars(select(Job.url).where(Job.company_id == company_id)))


def student_job_urls(db: Session, company_id: int) -> set[str]:
    return set(
        db.scalars(
            select(Job.url).where(Job.company_id == company_id, Job.status == "open", Job.job_type.in_(_STUDENT_TYPES))
        )
    )


def open_role_keys(db: Session, company_id: int) -> set[str]:
    return set(db.scalars(select(Job.dedupe_key).where(Job.company_id == company_id, Job.status == "open")))


def same_role(db: Session, company_id: int, role_key: str) -> Job | None:
    return db.scalar(
        select(Job)
        .where(Job.company_id == company_id, Job.dedupe_key == role_key, Job.status == "open")
        .order_by(Job.id)
        .limit(1)
    )


def count_tech(db: Session, company_id: int) -> int:
    return db.scalar(select(func.count()).select_from(Job).where(Job.company_id == company_id, Job.category == "tech"))


def count_student_jobs(db: Session, company_id: int) -> int:
    return db.scalar(
        select(func.count()).select_from(Job).where(Job.company_id == company_id, Job.job_type.in_(_STUDENT_TYPES))
    )


# ------------------------------------------------------------------ postings across employers
def undated_ids(db: Session, company_id: int | None, limit: int) -> list[int]:
    """Open postings with no date whose own page has not been read yet, newest first."""
    q = select(Job.id).where(
        Job.status == "open", Job.source == "company-site", Job.posted_at.is_(None), Job.date_checked_at.is_(None)
    )
    if company_id:
        q = q.where(Job.company_id == company_id)
    return list(db.scalars(q.order_by(Job.id.desc()).limit(limit)))


def open_jobs_for_links(db: Session, company_id: int | None, urls: set[str]):
    """The open jobs that may carry one of these links: one employer's, or those whose main link it is."""
    q = select(Job).where(Job.status == "open")
    q = q.where(Job.company_id == company_id) if company_id else q.where(Job.url.in_(urls))
    return db.scalars(q)
