"""The crawler operator's view of what is stored: browsing, filtering, bulk changes and export of companies and jobs."""

from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models import Company

COMPANY_STATUS = {
    "has_jobs": "EXISTS (SELECT 1 FROM jobs j WHERE j.company_id = c.id AND j.status = 'open')",
    "no_jobs": "c.last_scan IS NOT NULL AND NOT EXISTS (SELECT 1 FROM jobs j WHERE j.company_id = c.id AND j.status = 'open')",
    "failing": "c.fail_count > 0",
    "never": "c.last_scan IS NULL",
    "due": "(c.website IS NOT NULL OR c.ats_slug IS NOT NULL) AND (c.next_scan IS NULL OR c.next_scan <= now())",
    "no_site": "c.website IS NULL AND c.ats_slug IS NULL",
}
COMPANY_SORT = {
    "name": "name ASC",
    "last_scan": "last_scan DESC NULLS LAST",
    "jobs": "open_jobs DESC, name ASC",
    "failing": "fail_count DESC, name ASC",
    "newest": "id DESC",
}
JOB_SORT = {
    "newest": "j.first_seen DESC, j.id DESC",
    "oldest": "j.first_seen ASC, j.id ASC",
    "company": "c.name ASC, j.title ASC",
    "title": "j.title ASC",
}
EXPORTS = {
    "jobs": "SELECT j.id, c.name company, j.title, j.domain, j.job_type, j.location, j.city, j.status, j.posted_at, j.first_seen, j.last_seen, j.url FROM jobs j JOIN companies c ON c.id = j.company_id ORDER BY j.id",
    "companies": "SELECT id, name, website, careers_url, ats, ats_slug, city, source, sponsor_status, last_scan, next_scan, fail_count, scan_note FROM companies ORDER BY id",
}


# Every value from a request reaches SQL as a bound parameter. Only the fixed fragments above are put into the statement text.
def _company_where(q=None, status=None, country=None, city=None, source=None) -> tuple[str, dict]:
    w, a = ["TRUE"], {}
    if country:
        w.append("c.country = :ct")
        a["ct"] = country.upper()
    if city:
        w.append("c.city ILIKE :cy")
        a["cy"] = city
    if source == "board":
        w.append("c.source LIKE 'board:%'")
    elif source and source.startswith("board:"):
        w.append("c.source = :src")
        a["src"] = source
    elif source == "site":
        w.append("(c.source IS NULL OR c.source NOT LIKE 'board:%')")
    if q:
        w.append("(c.name ILIKE :q OR c.website ILIKE :q OR c.careers_url ILIKE :q)")
        a["q"] = f"%{q}%"
    if status and status != "all":
        w.append(COMPANY_STATUS[status])
    return " AND ".join(w), a


def _job_where(
    q=None,
    status=None,
    domain=None,
    company_id=None,
    older_than_days=None,
    country=None,
    city=None,
    sector=None,
    work_mode=None,
    source=None,
) -> tuple[str, dict]:
    w, a = ["TRUE"], {}
    if country:
        w.append(":ct = ANY(j.countries)")
        a["ct"] = country.upper()
    if city:
        w.append("j.city ILIKE :cy")
        a["cy"] = city
    if sector:
        w.append("j.sector = :sec")
        a["sec"] = sector
    if work_mode:
        w.append("j.work_mode = :wm")
        a["wm"] = work_mode
    if source == "board":
        w.append("j.source LIKE 'board:%'")
    elif source and source.startswith("board:"):
        w.append("j.source = :src")
        a["src"] = source
    elif source == "site":
        w.append("(j.source IS NULL OR j.source NOT LIKE 'board:%')")
    if q:
        w.append("(j.title ILIKE :q OR c.name ILIKE :q)")
        a["q"] = f"%{q}%"
    if status and status != "all":
        w.append("j.status = :st")
        a["st"] = status
    if domain:
        w.append("j.domain = :dm")
        a["dm"] = domain
    if company_id:
        w.append("j.company_id = :cid")
        a["cid"] = company_id
    if older_than_days:
        w.append("COALESCE(j.posted_at, j.first_seen::date) < current_date - :od")
        a["od"] = older_than_days
    return " AND ".join(w), a


def companies_page(db: Session, sort: str, page: int, limit: int, **filters) -> tuple[list[dict], int]:
    where, a = _company_where(**filters)
    total = db.execute(text(f"SELECT count(*) FROM companies c WHERE {where}"), a).scalar()
    rows = (
        db.execute(
            text(f"""SELECT * FROM (SELECT c.id, c.name, c.website, c.careers_url, c.ats, c.city, c.country, c.source, c.last_scan, c.next_scan, c.scan_note, c.fail_count, c.notes,
        (SELECT count(*) FROM jobs j WHERE j.company_id = c.id AND j.status = 'open') open_jobs FROM companies c WHERE {where}) t ORDER BY {COMPANY_SORT[sort]} LIMIT :l OFFSET :o"""),
            {**a, "l": limit, "o": (page - 1) * limit},
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows], total


def jobs_page(db: Session, sort: str, page: int, limit: int, **filters) -> tuple[list[dict], int]:
    where, a = _job_where(**filters)
    base = f"FROM jobs j JOIN companies c ON c.id = j.company_id WHERE {where}"
    total = db.execute(text(f"SELECT count(*) {base}"), a).scalar()
    rows = (
        db.execute(
            text(f"""SELECT j.id, j.title, j.url, j.location, j.city, j.country, j.countries, j.work_mode, j.sector, j.source, j.status, j.domain, j.job_type, j.posted_at, j.first_seen, j.last_seen, c.id company_id, c.name company,
        (SELECT count(*) FROM user_jobs u WHERE u.job_id = j.id) saved_by {base} ORDER BY {JOB_SORT[sort]} LIMIT :l OFFSET :o"""),
            {**a, "l": limit, "o": (page - 1) * limit},
        )
        .mappings()
        .all()
    )
    return [dict(r) for r in rows], total


def job_ids(db: Session, **filters) -> list[int]:
    where, a = _job_where(**filters)
    return [
        r[0]
        for r in db.execute(text(f"SELECT j.id FROM jobs j JOIN companies c ON c.id = j.company_id WHERE {where}"), a)
    ]


def delete_jobs(db: Session, ids: list[int]) -> int:
    return db.execute(text("DELETE FROM jobs WHERE id = ANY(:i)"), {"i": ids}).rowcount


def set_job_status(db: Session, ids: list[int], status: str) -> int:
    return db.execute(text("UPDATE jobs SET status = :s WHERE id = ANY(:i)"), {"s": status, "i": ids}).rowcount


def company_id_by_name(db: Session, name: str) -> int | None:
    return db.scalar(select(Company.id).where(Company.name == name))


def export_rows(db: Session, what: str):
    """The raw result, so the caller can stream it row by row."""
    return db.execute(text(EXPORTS[what]))
