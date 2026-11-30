"""What the /companies endpoints do. No web framework here: routes call these."""

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Company
from app.repositories import companies as repo
from app.services.jobs_service import logo_url


def _out(c: Company, open_jobs: int = 0) -> dict:
    return {
        "id": c.id,
        "name": c.name,
        "website": c.website,
        "careers_url": c.careers_url,
        "logo": logo_url(c.logo),
        "city": c.city,
        "description": c.description,
        "sponsor_status": c.sponsor_status,
        "sponsor_match": c.sponsor_match,
        "ats": c.ats,
        "last_scan": c.last_scan,
        "open_jobs": open_jobs,
    }


def list_companies(
    q: str = "",
    city: str = "",
    hiring: bool = False,
    sponsor: bool = False,
    page: int = 1,
    limit: int = 30,
    *,
    db: Session,
):
    rows, total = repo.directory(db, q, city, hiring, sponsor, page, limit)
    return {"items": [_out(c, n) for c, n in rows], "total": total, "page": page, "limit": limit}


def company(cid: int, db: Session):
    c = db.get(Company, cid)
    if not c:
        raise AppError(404, "company not found")
    return _out(c, repo.open_job_count(db, cid))
