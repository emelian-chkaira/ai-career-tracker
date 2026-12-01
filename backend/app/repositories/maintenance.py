"""Housekeeping over stored jobs: retention, the storage policy, domain backfill, clearing and merging duplicates."""

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Job

SAVED = "NOT EXISTS (SELECT 1 FROM user_jobs u WHERE u.job_id = jobs.id)"  # nobody has it in a pipeline


# ------------------------------------------------------------------ the retention and storage rules, as (condition, parameters)
def expired_longer_than(days: int) -> tuple[str, dict]:
    return f"status = 'expired' AND last_seen < now() - make_interval(days => :d) AND {SAVED}", {"d": days}


def past_age_limit(days: str) -> str:
    """Condition: the posting is over the age limit. `days` is SQL (a bound parameter or a number).
    A posting its employer's own site still listed within that period never is: the date on its page may be years old (a role that stays
    open), and deleting it only made the next scan add it again. Job-board and e-mail postings are judged by their date."""
    return (
        f"COALESCE(posted_at, first_seen::date) < current_date - {days} "
        f"AND NOT (coalesce(source, '') = 'company-site' AND status = 'open' AND last_seen >= current_date - {days})"
    )


def older_than(days: int) -> tuple[str, dict]:
    return f"{past_age_limit(':d')} AND {SAVED}", {"d": days}


def outside_fields(domains: list[str], sectors: list[str]) -> tuple[str, dict]:
    """A tech job whose domain is not kept, or a job of a sector nobody here looks for."""
    sql = (
        "domain IS NOT NULL AND NOT ((sector = 'tech' AND (coalesce(array_length(CAST(:s AS text[]), 1), 0) = 0 OR 'tech' = ANY(CAST(:s AS text[]))) "
        "AND (coalesce(array_length(CAST(:k AS text[]), 1), 0) = 0 OR domain = ANY(CAST(:k AS text[])))) OR (sector <> 'tech' AND sector = ANY(CAST(:s AS text[])))) AND "
        + SAVED
    )
    return sql, {"k": domains, "s": sectors}


EVERY_JOB: tuple[str, dict] = ("TRUE", {})
NO_DOMAIN: tuple[str, dict] = ("domain IS NULL", {})


# The condition text only ever comes from the rules above; values are bound parameters.
def count_jobs(db: Session, rule: tuple[str, dict]) -> int:
    return db.execute(text(f"SELECT count(*) FROM jobs WHERE {rule[0]}"), rule[1]).scalar() or 0


def delete_jobs(db: Session, rule: tuple[str, dict]) -> int:
    return db.execute(text(f"DELETE FROM jobs WHERE {rule[0]}"), rule[1]).rowcount


def delete_all_companies(db: Session) -> int:
    return db.execute(text("DELETE FROM companies")).rowcount


def count_companies(db: Session) -> int:
    return db.execute(text("SELECT count(*) FROM companies")).scalar() or 0


# ------------------------------------------------------------------ domains
def rows_to_classify(db: Session, only_missing: bool):
    """(id, title, start of the description, skills joined by commas)."""
    q = (
        "SELECT j.id, j.title, left(j.description, 3000), coalesce(string_agg(s.skill, ','), '') FROM jobs j LEFT JOIN job_skills s ON s.job_id = j.id "
        + ("WHERE j.domain IS NULL " if only_missing else "")
        + "GROUP BY j.id"
    )
    return db.execute(text(q)).all()


def set_domain(db: Session, job_id: int, domain: str) -> None:
    db.execute(text("UPDATE jobs SET domain = :d WHERE id = :i"), {"d": domain, "i": job_id})


# ------------------------------------------------------------------ duplicates
def move_mail_events(db: Session, from_company: int, to_company: int) -> None:
    db.execute(
        text("UPDATE mail_events SET company_id = :k WHERE company_id = :d"), {"k": to_company, "d": from_company}
    )


def open_jobs(db: Session):
    return db.scalars(select(Job).where(Job.status == "open"))


def role_key_rows(db: Session):
    """(id, company id, title) of every job."""
    return db.execute(text("SELECT id, company_id, title FROM jobs")).all()


def set_role_keys(db: Session, rows: list[dict]) -> None:
    db.execute(text("UPDATE jobs SET dedupe_key = :k WHERE id = :id AND dedupe_key IS DISTINCT FROM :k"), rows)


def duplicate_groups(db: Session):
    """(company id, role key, job ids) for every open role stored more than once."""
    return db.execute(
        text(
            """SELECT company_id, dedupe_key, array_agg(id ORDER BY id) FROM jobs WHERE status = 'open' GROUP BY 1, 2 HAVING count(*) > 1"""
        )
    ).all()


def open_with_alternates(db: Session, more_than: int):
    """Open jobs listed under more than `more_than` other links."""
    return db.scalars(
        select(Job).where(Job.status == "open", text(f"jsonb_array_length(jobs.alternates) > {int(more_than)}"))
    )
