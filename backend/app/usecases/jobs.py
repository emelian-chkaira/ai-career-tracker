"""What the /jobs endpoints do. No web framework here: routes call these."""

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import User
from app.repositories import jobs as repo
from app.repositories import pipeline as pipeline_repo
from app.schemas.jobs import CollectIn
from app.services import jobs_service, task_service
from app.services import search_service as ss


def list_jobs(p: ss.SearchParams, db: Session, user: User | None):
    return jobs_service.search(db, p, user)


def search_post(p: ss.SearchParams, db: Session, user: User | None):
    return jobs_service.search(db, p, user)


def sectors_list(db: Session):
    from app.crawler import places, sectors

    n = repo.open_by_sector(db)
    c = repo.open_by_country(db)
    m = repo.open_by_work_mode(db)
    geo = places.public()
    return {
        "sectors": [{**x, "jobs": n.get(x["key"], 0)} for x in sectors.public()],
        "countries": [{**x, "jobs": c.get(x["code"], 0)} for x in geo["countries"]],
        "regions": [{**r, "jobs": repo.open_in_countries(db, r["countries"])} for r in geo["regions"]],
        "work_modes": [
            {"key": k, "label": l, "jobs": m.get(k, 0)}
            for k, l in (("onsite", "On-site"), ("hybrid", "Hybrid"), ("remote", "Remote"))
        ],
    }


def coverage(
    country: list[str] | None = None, region: list[str] | None = None, *, db: Session, user: User | None = None
):
    from app.crawler import places
    from app.services import coverage_service

    codes = (
        places.expand(country or [], region or [])
        if (country or region)
        else (coverage_service.wanted_countries(user.profile or {}) if user else [])
    )
    return coverage_service.report(db, codes)


def collect(body: CollectIn, db: Session, user: User):
    from app.crawler import places
    from app.services import coverage_service

    codes = places.expand(body.country, body.region)
    if len(codes) > 60:
        raise AppError(400, "too many countries at once")
    return coverage_service.ensure(db, user, codes)


def suggest(q: str = "", *, db: Session):
    q = q.strip().lower()
    if len(q) < 2:
        return {"skills": [], "companies": [], "titles": [], "concepts": []}
    from app.crawler.search import ONTOLOGY

    return {
        "skills": repo.skills_starting(db, q),
        "companies": repo.companies_starting(db, q),
        "titles": repo.titles_containing_word(db, q),
        "concepts": [k for k in ONTOLOGY if k.startswith(q)][:5],
    }


def job_detail(job_id: int, db: Session, user: User | None):
    j = repo.with_details(db, job_id)
    if not j:
        raise AppError(404, "job not found")
    if j.source == "company-site" and (
        len(j.description or "") < 200 or (not j.posted_at and not j.date_checked_at)
    ):  # lazily read the employer's own page
        from app.services import ingest_service

        try:
            ingest_service.read_posting(db, j)
            db.commit()
        except Exception:
            db.rollback()
    stage = pipeline_repo.get(db, user.id, j.id) if user else None
    ai = None
    if user:
        from app.services import fit_service

        fit_service.ensure_match(db, user)
        ai = fit_service.out(fit_service.scores_for(db, user.id, [j.id]).get(j.id))
    return jobs_service.to_out(j, user, {j.id: stage.stage} if stage else {}, full=True, ai=ai)


def live_search(q: str, db: Session):
    t = task_service.enqueue(db, "live_search", {"q": q.strip()})
    return {"task_id": t.id, "status": t.status}
