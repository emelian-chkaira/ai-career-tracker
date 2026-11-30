"""What the /admin endpoints do. No web framework here: routes call these."""

import csv
import io
import re as _re

from sqlalchemy.orm import Session

from app.core.errors import AppError
from app.models import Company, Task, User
from app.repositories import catalogue, crawl_stats, queue
from app.repositories import users as user_repo
from app.schemas.admin import BoardPlanIn, BulkCompanies, CompanyPatch, JobBulk, PerfIn, PolicyIn, ScheduleIn, TaskIn
from app.services import maintenance_service, policy_service, task_service

KINDS = {
    "dedupe_jobs",
    "board_search",
    "discover_country",
    "scan_all",
    "scan_due",
    "scan_unscanned",
    "scan_company",
    "discover",
    "census",
    "internships",
    "broad_sources",
    "logos",
    "sponsors_refresh",
    "embed",
    "live_search",
}


def _perf(db: Session):
    from app.services import perf_service as pf
    from app.services import schedule_service as sch

    return {
        **pf.current(),
        "parallel": sch.current(db)["parallel"],
        "defaults": pf.defaults(),
        "limits": {**pf.LIMITS, "parallel": (1, 40)},
    }


def _url(v: str | None) -> str | None:
    v = (v or "").strip()
    if not v:
        return None
    if not _re.match(r"https?://", v):
        v = "https://" + v
    return v


# ------------------------------------------------------------------ jobs: browse / bulk change / export


def create_task(body: TaskIn, db: Session):
    if body.kind not in KINDS:
        raise AppError(400, f"kind must be one of {sorted(KINDS)}")
    t = task_service.enqueue(db, body.kind, body.payload)
    return {"id": t.id, "status": t.status}


def tasks(db: Session):
    rows = queue.latest(db)
    why = task_service.waiting_reasons(db)
    return [
        {
            "id": t.id,
            "kind": t.kind,
            "status": t.status,
            "progress": t.progress,
            "error": t.error,
            "created_at": t.created_at,
            "finished_at": t.finished_at,
            "waiting": why.get(t.id),
        }
        for t in rows
    ]


def stats(db: Session):
    return {**crawl_stats.totals(db), "scan_outcomes": crawl_stats.scan_outcomes(db)}


def pipeline(db: Session):
    """The crawl as steps, each with its live numbers."""
    from app.core.config import settings
    from app.services import schedule_service as sch

    def last(kinds):
        return crawl_stats.last_task(db, kinds)

    sc = sch.current(db)
    pol = policy_service.current()
    return {
        "discover": {
            **crawl_stats.discover_step(db),
            "last": last(["discover", "discover_country", "broad_sources", "census"]),
        },
        "locate": crawl_stats.locate_step(db),
        "read": {**crawl_stats.read_step(db), "revisit_hours": sc["revisit_hours"], "parallel": sc["parallel"]},
        "understand": crawl_stats.understand_step(db),
        "keep": {
            **{k: pol[k] for k in ("countries", "keep_remote", "max_job_age_days", "delete_expired_after_days")},
            **crawl_stats.keep_step(db),
        },
        "notify": crawl_stats.notify_step(db),
        "boards": {
            "enabled": bool(settings.board_sites.strip()),
            "jobs": crawl_stats.board_jobs(db),
            "last": last(["board_search"]),
            "every_hours": settings.board_every_hours,
        },
    }


def worker(db: Session):
    from app.services import schedule_service

    a = crawl_stats.worker_activity(db)
    st = schedule_service.status(db)
    idle, due, per_10 = a["idle_seconds"], a["due"], a["last_10_minutes"]
    return {
        "running": st["state"] in ("running", "idle") and idle is not None and idle < 300,
        "idle_seconds": int(idle) if idle is not None else None,
        "status": st,
        "tasks": a["running_tasks"],
        "schedule": schedule_service.current(db),
        "total": a["total"],
        "due": due,
        "per_min": a["per_min"],
        "recent": a["recent"],
        "rate_per_min": round(per_10 / 10, 1),
        "eta_minutes": round(due / (per_10 / 10)) if per_10 else None,
        "open_jobs": a["open_jobs"],
        "new_jobs_hour": a["new_jobs_hour"],
        "saved_careers_pages": a["saved_careers_pages"],
    }


def policy(db: Session):
    from app.crawler import places
    from app.services import focus_service

    return {
        **policy_service.current(),
        "defaults": policy_service.defaults(),
        "places": places.public(),
        "derived": focus_service.derive(),
        **crawl_stats.stored_job_breakdown(db),
    }


def boards_overview(db: Session):
    from app.core.config import settings
    from app.crawler import boards
    from app.services import boards_service as bs

    return {
        "enabled": bool(bs.configured()),
        "installed": boards.available(),
        "every_hours": settings.board_every_hours,
        "health": bs.health(db),
        "plan": bs.plan(db),
    }


def boards_plan(body: BoardPlanIn, db: Session):
    from app.services import boards_service as bs

    return bs.plan(db, body.sites or None, body.terms or None, [c.upper() for c in body.countries] or None)


def get_schedule(db: Session):
    from app.services import schedule_service as sch

    v = sch.current(db)
    ok, why, nxt = sch.window(v)
    return {**v, "allowed_now": ok, "why": why, "next_start": nxt}


def put_schedule(body: ScheduleIn, db: Session):
    from app.services import schedule_service as sch

    try:
        v = sch.save(db, body.model_dump())
    except ValueError as e:
        raise AppError(400, str(e)) from e
    ok, why, nxt = sch.window(v)
    return {**v, "allowed_now": ok, "why": why, "next_start": nxt}


def get_perf(db: Session):
    return _perf(db)


def put_perf(body: PerfIn, db: Session):
    from app.services import perf_service as pf

    try:
        pf.save(db, body.model_dump())
    except ValueError as e:
        raise AppError(400, str(e)) from e
    return _perf(db)


def reset_perf(db: Session):
    from app.services import perf_service as pf

    pf.reset(db)
    return _perf(db)


def set_policy(body: PolicyIn, db: Session):
    try:
        policy_service.save(
            db,
            body.keep_domains,
            body.max_job_age_days,
            body.delete_expired_after_days,
            body.countries,
            body.keep_remote,
            body.keep_sectors,
            body.fields_mode,
        )
    except ValueError as e:
        raise AppError(400, str(e)) from e
    return policy(db)


def reset_policy(db: Session):
    policy_service.reset(db)
    return policy(db)


def maintenance_preview(action: str, db: Session):
    if action not in maintenance_service.ACTIONS:
        raise AppError(404, f"action must be one of {sorted(maintenance_service.ACTIONS)}")
    return maintenance_service.preview(db, action)


def maintenance(action: str, body: dict | None = None, *, db: Session):
    if action not in maintenance_service.ACTIONS:
        raise AppError(404, f"action must be one of {sorted(maintenance_service.ACTIONS)}")
    if action in maintenance_service.DESTRUCTIVE and not (body or {}).get("confirm"):
        raise AppError(400, 'this deletes data and cannot be undone: send {"confirm": true}')
    return maintenance_service.ACTIONS[action](db)


def users(db: Session):
    return [
        {"id": str(u.id), "email": u.email, "role": u.role, "active": u.is_active, "created_at": u.created_at}
        for u in user_repo.newest(db)
    ]


def update_user(uid: str, body: dict, db: Session):
    import uuid

    u = db.get(User, uuid.UUID(uid))
    if not u:
        raise AppError(404)
    if "role" in body and body["role"] in ("user", "admin"):
        u.role = body["role"]
    if "is_active" in body:
        u.is_active = bool(body["is_active"])
    db.commit()
    return {"ok": True}


def add_company(body: dict, db: Session):
    from app.services import ingest_service as ing

    c = ing.add_company(db, body["name"], body.get("website"), body.get("careers_url"), body.get("kvk"))
    db.commit()
    return {"id": c.id, "name": c.name}


def delete_company(cid: int, db: Session):
    c = db.get(Company, cid)
    if c:
        db.delete(c)
        db.commit()


def source_health(db: Session):
    return crawl_stats.source_health(db)


def filters(db: Session):
    return crawl_stats.filter_options(db)


def list_companies(
    q: str | None = None,
    status: str | None = None,
    country: str | None = None,
    city: str | None = None,
    source: str | None = None,
    sort: str = "name",
    page: int = 1,
    limit: int = 25,
    *,
    db: Session,
):
    if sort not in catalogue.COMPANY_SORT:
        raise AppError(400, f"sort must be one of {sorted(catalogue.COMPANY_SORT)}")
    if status and status != "all" and status not in catalogue.COMPANY_STATUS:
        raise AppError(400, f"status must be one of {['all', *catalogue.COMPANY_STATUS]}")
    limit = max(1, min(limit, 100))
    items, total = catalogue.companies_page(
        db, sort, max(page, 1), limit, q=q, status=status, country=country, city=city, source=source
    )
    return {"items": items, "total": total, "page": page, "limit": limit}


def patch_company(cid: int, body: CompanyPatch, db: Session):
    c = db.get(Company, cid)
    if not c:
        raise AppError(404)
    if body.name is not None:
        n = body.name.strip()
        if not n:
            raise AppError(400, "name cannot be empty")
        if n != c.name and catalogue.company_id_by_name(db, n):
            raise AppError(409, "a company with that name already exists")
        c.name = n
    if body.website is not None:
        c.website = _url(body.website)
    if body.notes is not None:
        c.notes = body.notes.strip() or None
    if body.careers_url is not None and _url(body.careers_url) != c.careers_url:
        c.careers_url = _url(body.careers_url)
        c.ats = c.ats_slug = c.resolved_via = None
        c.next_scan = None
        c.fail_count = 0
    db.commit()
    return {"ok": True}


def scan_one(cid: int, db: Session):
    c = db.get(Company, cid)
    if not c:
        raise AppError(404)
    c.next_scan = None
    db.commit()
    t = task_service.enqueue(db, "scan_company", {"id": cid})
    return {"task_id": t.id}


def bulk_companies(body: BulkCompanies, db: Session):
    from urllib.parse import urlparse

    from app.services import ingest_service as ing

    added, existing, bad = 0, 0, []
    for raw in body.text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [x.strip() for x in _re.split(r"\s*[|,;\t]\s*", line, maxsplit=1)]
        name, site = (parts[0], parts[1] if len(parts) > 1 else None)
        if (
            _re.match(r"^(https?://)?[\w-]+(\.[\w-]+)+(/.*)?$", name) and not site
        ):  # just a website: derive the name from the domain
            site, host = name, urlparse(_url(name)).netloc.lower().removeprefix("www.")
            name = host.split(".")[-2].capitalize() if host.count(".") else host
        if not name or len(name) > 200:
            bad.append(line[:60])
            continue
        before = catalogue.company_id_by_name(db, name)
        ing.add_company(db, name, website=_url(site), source="manual")
        existing += bool(before)
        added += not before
    db.commit()
    task = task_service.enqueue(db, "scan_unscanned").id if body.scan and added else None
    return {"added": added, "already_known": existing, "ignored": bad, "scan_task_id": task}


def list_jobs(
    q: str | None = None,
    status: str | None = "open",
    domain: str | None = None,
    company_id: int | None = None,
    older_than_days: int | None = None,
    country: str | None = None,
    city: str | None = None,
    sector: str | None = None,
    work_mode: str | None = None,
    source: str | None = None,
    sort: str = "newest",
    page: int = 1,
    limit: int = 25,
    *,
    db: Session,
):
    if sort not in catalogue.JOB_SORT:
        raise AppError(400, f"sort must be one of {sorted(catalogue.JOB_SORT)}")
    limit = max(1, min(limit, 100))
    items, total = catalogue.jobs_page(
        db,
        sort,
        max(page, 1),
        limit,
        q=q,
        status=status,
        domain=domain,
        company_id=company_id,
        older_than_days=older_than_days,
        country=country,
        city=city,
        sector=sector,
        work_mode=work_mode,
        source=source,
    )
    return {"items": items, "total": total, "page": page, "limit": limit}


def jobs_bulk(body: JobBulk, user: User, db: Session):
    if body.action not in ("delete", "expire", "reopen"):
        raise AppError(400, "action must be delete, expire or reopen")
    if body.action == "delete" and user.role != "admin":
        raise AppError(403, "only an admin can delete jobs")
    if body.all_matching:
        if not body.confirm:
            raise AppError(400, "this changes every matching job: send confirm=true")
        ids = catalogue.job_ids(
            db,
            q=body.q,
            status=body.status,
            domain=body.domain,
            company_id=body.company_id,
            older_than_days=body.older_than_days,
            country=body.country,
            city=body.city,
            sector=body.sector,
            work_mode=body.work_mode,
            source=body.source,
        )
    else:
        ids = body.ids[:5000]
    if not ids:
        return {"changed": 0}
    if body.action == "delete":
        n = catalogue.delete_jobs(db, ids)
    else:
        n = catalogue.set_job_status(db, ids, "expired" if body.action == "expire" else "open")
    db.commit()
    return {"changed": n}


def cancel_task(tid: int, db: Session):
    import datetime as dt

    t = db.get(Task, tid)
    if not t:
        raise AppError(404)
    if t.status in ("queued", "running", "paused"):
        t.status, t.error, t.finished_at = "failed", task_service.STOPPED, dt.datetime.now(dt.UTC)
        db.commit()
    return {"ok": True, "status": t.status}


def pause_task(tid: int, db: Session):
    t = db.get(Task, tid)
    if not t:
        raise AppError(404)
    if t.status == "running":
        t.status = "paused"
        db.commit()
    return {"ok": True, "status": t.status}


def resume_task(tid: int, db: Session):
    t = db.get(Task, tid)
    if not t:
        raise AppError(404)
    if t.status == "paused":
        t.status = "running"
        db.commit()
    return {"ok": True, "status": t.status}


def clear_tasks(db: Session):
    n = queue.remove_finished(db)
    db.commit()
    return {"removed": n}


def export_csv(what: str, db: Session):
    """The CSV, row by row."""
    if what not in catalogue.EXPORTS:
        raise AppError(404, "export jobs or companies")

    def rows():
        res = catalogue.export_rows(db, what)
        buf = io.StringIO()
        w = csv.writer(buf)
        w.writerow(res.keys())
        yield buf.getvalue()
        for r in res:
            buf.seek(0)
            buf.truncate()
            w.writerow(["" if v is None else str(v) for v in r])
            yield buf.getvalue()

    return rows()
