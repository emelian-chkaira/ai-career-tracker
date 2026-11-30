"""What the /admin endpoints do. No web framework here: routes call these."""
from sqlalchemy import select, text
from sqlalchemy.orm import Session
from app.models import Task, Company, User
from app.services import task_service, maintenance_service, policy_service
import re as _re
from app.core.errors import AppError
from app.schemas.admin import BoardPlanIn, BulkCompanies, CompanyPatch, JobBulk, PerfIn, PolicyIn, ScheduleIn, TaskIn
import csv, io


KINDS = {"dedupe_jobs", "board_search", "discover_country", "scan_all", "scan_due", "scan_unscanned", "scan_company", "discover", "census", "internships", "broad_sources", "logos", "sponsors_refresh", "embed", "live_search"}


def _perf(db: Session):
    from app.services import perf_service as pf
    from app.services import schedule_service as sch
    return {**pf.current(), "parallel": sch.current(db)["parallel"], "defaults": pf.defaults(), "limits": {**pf.LIMITS, "parallel": (1, 40)}}


CO_FILTERS = {
    "has_jobs": "EXISTS (SELECT 1 FROM jobs j WHERE j.company_id = c.id AND j.status = 'open')",
    "no_jobs": "c.last_scan IS NOT NULL AND NOT EXISTS (SELECT 1 FROM jobs j WHERE j.company_id = c.id AND j.status = 'open')",
    "failing": "c.fail_count > 0",
    "never": "c.last_scan IS NULL",
    "due": "(c.website IS NOT NULL OR c.ats_slug IS NOT NULL) AND (c.next_scan IS NULL OR c.next_scan <= now())",
    "no_site": "c.website IS NULL AND c.ats_slug IS NULL",
}


CO_SORT = {"name": "name ASC", "last_scan": "last_scan DESC NULLS LAST", "jobs": "open_jobs DESC, name ASC", "failing": "fail_count DESC, name ASC", "newest": "id DESC"}


def _co_where(q: str | None, status: str | None, country: str | None = None, city: str | None = None, source: str | None = None) -> tuple[str, dict]:
    w, a = ["TRUE"], {}
    if country: w.append("c.country = :ct"); a["ct"] = country.upper()
    if city: w.append("c.city ILIKE :cy"); a["cy"] = city
    if source == "board": w.append("c.source LIKE 'board:%'")
    elif source and source.startswith("board:"): w.append("c.source = :src"); a["src"] = source
    elif source == "site": w.append("(c.source IS NULL OR c.source NOT LIKE 'board:%')")
    if q: w.append("(c.name ILIKE :q OR c.website ILIKE :q OR c.careers_url ILIKE :q)"); a["q"] = f"%{q}%"
    if status and status != "all":
        if status not in CO_FILTERS: raise AppError(400, f"status must be one of {['all', *CO_FILTERS]}")
        w.append(CO_FILTERS[status])
    return " AND ".join(w), a


def _url(v: str | None) -> str | None:
    v = (v or "").strip()
    if not v: return None
    if not _re.match(r"https?://", v): v = "https://" + v
    return v


# ------------------------------------------------------------------ jobs: browse / bulk change / export
JOB_SORT = {"newest": "j.first_seen DESC, j.id DESC", "oldest": "j.first_seen ASC, j.id ASC", "company": "c.name ASC, j.title ASC", "title": "j.title ASC"}


def _job_where(q, status, domain, company_id, older_than_days, no_domain=False, country=None, city=None, sector=None, work_mode=None, source=None) -> tuple[str, dict]:
    w, a = ["TRUE"], {}
    if country: w.append(":ct = ANY(j.countries)"); a["ct"] = country.upper()
    if city: w.append("j.city ILIKE :cy"); a["cy"] = city
    if sector: w.append("j.sector = :sec"); a["sec"] = sector
    if work_mode: w.append("j.work_mode = :wm"); a["wm"] = work_mode
    if source == "board": w.append("j.source LIKE 'board:%'")
    elif source and source.startswith("board:"): w.append("j.source = :src"); a["src"] = source
    elif source == "site": w.append("(j.source IS NULL OR j.source NOT LIKE 'board:%')")
    if q: w.append("(j.title ILIKE :q OR c.name ILIKE :q)"); a["q"] = f"%{q}%"
    if status and status != "all": w.append("j.status = :st"); a["st"] = status
    if domain: w.append("j.domain = :dm"); a["dm"] = domain
    if company_id: w.append("j.company_id = :cid"); a["cid"] = company_id
    if older_than_days: w.append("COALESCE(j.posted_at, j.first_seen::date) < current_date - :od"); a["od"] = older_than_days
    return " AND ".join(w), a


def create_task(body: TaskIn, db: Session):
    if body.kind not in KINDS: raise AppError(400, f"kind must be one of {sorted(KINDS)}")
    t = task_service.enqueue(db, body.kind, body.payload); return {"id": t.id, "status": t.status}


def tasks(db: Session):
    rows = list(db.scalars(select(Task).order_by(Task.id.desc()).limit(30)))
    why = task_service.waiting_reasons(db)
    return [{"id": t.id, "kind": t.kind, "status": t.status, "progress": t.progress, "error": t.error, "created_at": t.created_at, "finished_at": t.finished_at,
             "waiting": why.get(t.id)} for t in rows]


def stats(db: Session):
    one = lambda sql: db.execute(text(sql)).scalar()
    return {"users": one("SELECT count(*) FROM users"), "companies": one("SELECT count(*) FROM companies"), "companies_scanned": one("SELECT count(*) FROM companies WHERE last_scan IS NOT NULL"),
            "companies_with_jobs": one("SELECT count(DISTINCT company_id) FROM jobs WHERE status='open'"), "open_jobs": one("SELECT count(*) FROM jobs WHERE status='open'"),
            "embedded_jobs": one("SELECT count(*) FROM jobs WHERE embedding IS NOT NULL"), "sponsors": one("SELECT count(*) FROM sponsors"),
            "saved_searches": one("SELECT count(*) FROM saved_searches"), "emails_pending": one("SELECT count(*) FROM email_outbox WHERE status='pending'"),
            "scan_outcomes": [dict(note=r[0], n=r[1]) for r in db.execute(text("SELECT split_part(scan_note,' (',1) n, count(*) FROM companies WHERE last_scan IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 12"))]}


def pipeline(db: Session):
    from app.services import schedule_service as sch, policy_service
    from app.core.config import settings
    one = lambda sql, **a: db.execute(text(sql), a).scalar()
    last = lambda kinds: (lambda r: {"kind": r[0], "status": r[1], "at": (r[2] or r[3]).isoformat() if (r[2] or r[3]) else None} if r else None)(
        db.execute(text("SELECT kind, status, finished_at, created_at FROM tasks WHERE kind = ANY(:k) ORDER BY id DESC LIMIT 1"), {"k": kinds}).first())
    sc = sch.current(db); pol = policy_service.current()
    return {
        "discover": {"companies": one("SELECT count(*) FROM companies"), "by_source": [dict(source=r[0], n=r[1]) for r in db.execute(text(
            "SELECT coalesce(split_part(source,' (',1),'seed list'), count(*) FROM companies GROUP BY 1 ORDER BY 2 DESC LIMIT 6"))],
            "last": last(["discover", "discover_country", "broad_sources", "census"])},
        "locate": {"with_careers_page": one("SELECT count(*) FROM companies WHERE careers_url IS NOT NULL OR ats_slug IS NOT NULL"),
                   "with_job_system": one("SELECT count(*) FROM companies WHERE ats IS NOT NULL AND ats NOT LIKE 'board:%'"),
                   "not_found": one("SELECT count(*) FROM companies WHERE scan_note ILIKE '%not found%'"), "never_visited": one("SELECT count(*) FROM companies WHERE last_scan IS NULL")},
        "read": {"visited_hour": one("SELECT count(*) FROM companies WHERE last_scan > now() - interval '1 hour'"), "visited_day": one("SELECT count(*) FROM companies WHERE last_scan > now() - interval '1 day'"),
                 "due": one("SELECT count(*) FROM companies WHERE (website IS NOT NULL OR ats_slug IS NOT NULL) AND (next_scan IS NULL OR next_scan <= now())"),
                 "revisit_hours": sc["revisit_hours"], "parallel": sc["parallel"]},
        "understand": {"open_jobs": one("SELECT count(*) FROM jobs WHERE status='open'"), "embedded": one("SELECT count(*) FROM jobs WHERE status='open' AND embedding IS NOT NULL"),
                       "by_sector": [dict(key=r[0], n=r[1]) for r in db.execute(text("SELECT sector, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC LIMIT 6"))],
                       "by_mode": [dict(key=r[0], n=r[1]) for r in db.execute(text("SELECT work_mode, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"))]},
        "keep": {"countries": pol["countries"], "keep_remote": pol["keep_remote"], "max_job_age_days": pol["max_job_age_days"], "delete_expired_after_days": pol["delete_expired_after_days"],
                 "new_day": one("SELECT count(*) FROM jobs WHERE first_seen > now() - interval '1 day'"), "expired_day": one("SELECT count(*) FROM jobs WHERE status='expired' AND last_seen > now() - interval '1 day'")},
        "notify": {"saved_searches": one("SELECT count(*) FROM saved_searches"), "alerts_day": one("SELECT count(*) FROM notifications WHERE created_at > now() - interval '1 day'"),
                   "emails_pending": one("SELECT count(*) FROM email_outbox WHERE status='pending'")},
        "boards": {"enabled": bool(settings.board_sites.strip()), "jobs": one("SELECT count(*) FROM jobs WHERE status='open' AND source LIKE 'board:%'"),
                   "last": last(["board_search"]), "every_hours": settings.board_every_hours},
    }


def worker(db: Session):
    one = lambda sql: db.execute(text(sql)).scalar()
    per_min = [{"t": r[0].isoformat(), "n": r[1]} for r in db.execute(text(
        "SELECT date_trunc('minute', last_scan) m, count(*) FROM companies WHERE last_scan > now() - interval '30 minutes' GROUP BY 1 ORDER BY 1"))]
    recent = [{"name": r[0], "ats": r[1], "note": r[2], "at": r[3].isoformat()} for r in db.execute(text(
        "SELECT name, ats, scan_note, last_scan FROM companies WHERE last_scan IS NOT NULL ORDER BY last_scan DESC LIMIT 15"))]
    idle = one("SELECT extract(epoch FROM now() - max(last_scan)) FROM companies")
    total = one("SELECT count(*) FROM companies WHERE (website IS NOT NULL OR ats_slug IS NOT NULL) AND coalesce(ats,'') NOT LIKE 'board:%'")
    due = one("SELECT count(*) FROM companies WHERE (website IS NOT NULL OR ats_slug IS NOT NULL) AND coalesce(ats,'') NOT LIKE 'board:%' AND (next_scan IS NULL OR next_scan <= now())")
    last10 = one("SELECT count(*) FROM companies WHERE last_scan > now() - interval '10 minutes'")
    from app.services import schedule_service
    st = schedule_service.status(db)
    running_tasks = [{"id": r[0], "kind": r[1], "started_at": r[2].isoformat() if r[2] else None, "progress": r[3]} for r in db.execute(text(
        "SELECT id, kind, started_at, progress FROM tasks WHERE status='running' ORDER BY started_at DESC LIMIT 5"))]
    return {"running": st["state"] in ("running", "idle") and idle is not None and idle < 300, "idle_seconds": int(idle) if idle is not None else None,
            "status": st, "tasks": running_tasks, "schedule": schedule_service.current(db),
            "total": total, "due": due, "per_min": per_min, "recent": recent,
            "rate_per_min": round(last10 / 10, 1), "eta_minutes": round(due / (last10 / 10)) if last10 else None,
            "open_jobs": one("SELECT count(*) FROM jobs WHERE status='open'"),
            "new_jobs_hour": one("SELECT count(*) FROM jobs WHERE first_seen > now() - interval '1 hour'"),
            "saved_careers_pages": one("SELECT count(*) FROM companies WHERE careers_url IS NOT NULL")}


def policy(db: Session):
    from app.crawler import places
    from app.services import focus_service
    return {**policy_service.current(), "defaults": policy_service.defaults(), "places": places.public(), "derived": focus_service.derive(),
            "by_sector": dict(db.execute(text("SELECT sector, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC")).all()),
            "by_country": dict(db.execute(text("SELECT cc, count(*) FROM jobs, unnest(countries) cc WHERE status='open' GROUP BY 1 ORDER BY 2 DESC")).all()),
            "by_age": dict(zip(("older_10", "older_30", "older_90", "older_180", "undated", "open"), db.execute(text(      # for the "How recent" choice: what each limit would remove
                "SELECT " + ", ".join(f"count(*) FILTER (WHERE COALESCE(posted_at, first_seen::date) < current_date - {d})" for d in (10, 30, 90, 180)) + ", count(*) FILTER (WHERE posted_at IS NULL), count(*) FROM jobs WHERE status='open'")).one())), "by_domain": {(r[0] or "unclassified"): r[1] for r in db.execute(text("SELECT domain, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"))}}


def boards_overview(db: Session):
    from app.crawler import boards
    from app.services import boards_service as bs
    from app.core.config import settings
    return {"enabled": bool(bs.configured()), "installed": boards.available(), "every_hours": settings.board_every_hours,
            "health": bs.health(db), "plan": bs.plan(db)}


def boards_plan(body: BoardPlanIn, db: Session):
    from app.services import boards_service as bs
    return bs.plan(db, body.sites or None, body.terms or None, [c.upper() for c in body.countries] or None)


def get_schedule(db: Session):
    from app.services import schedule_service as sch
    v = sch.current(db); ok, why, nxt = sch.window(v)
    return {**v, "allowed_now": ok, "why": why, "next_start": nxt}


def put_schedule(body: ScheduleIn, db: Session):
    from app.services import schedule_service as sch
    try: v = sch.save(db, body.model_dump())
    except ValueError as e: raise AppError(400, str(e))
    ok, why, nxt = sch.window(v); return {**v, "allowed_now": ok, "why": why, "next_start": nxt}


def get_perf(db: Session):
    return _perf(db)


def put_perf(body: PerfIn, db: Session):
    from app.services import perf_service as pf
    try: pf.save(db, body.model_dump())
    except ValueError as e: raise AppError(400, str(e))
    return _perf(db)


def reset_perf(db: Session):
    from app.services import perf_service as pf
    pf.reset(db); return _perf(db)


def set_policy(body: PolicyIn, db: Session):
    try: policy_service.save(db, body.keep_domains, body.max_job_age_days, body.delete_expired_after_days, body.countries, body.keep_remote, body.keep_sectors, body.fields_mode)
    except ValueError as e: raise AppError(400, str(e))
    return policy(db)


def reset_policy(db: Session):
    policy_service.reset(db); return policy(db)


def maintenance_preview(action: str, db: Session):
    if action not in maintenance_service.ACTIONS: raise AppError(404, f"action must be one of {sorted(maintenance_service.ACTIONS)}")
    return maintenance_service.preview(db, action)


def maintenance(action: str, body: dict | None = None, *, db: Session):
    if action not in maintenance_service.ACTIONS: raise AppError(404, f"action must be one of {sorted(maintenance_service.ACTIONS)}")
    if action in maintenance_service.DESTRUCTIVE and not (body or {}).get("confirm"): raise AppError(400, "this deletes data and cannot be undone: send {\"confirm\": true}")
    return maintenance_service.ACTIONS[action](db)


def users(db: Session):
    return [{"id": str(u.id), "email": u.email, "role": u.role, "active": u.is_active, "created_at": u.created_at} for u in db.scalars(select(User).order_by(User.created_at.desc()).limit(200))]


def update_user(uid: str, body: dict, db: Session):
    import uuid
    u = db.get(User, uuid.UUID(uid))
    if not u: raise AppError(404)
    if "role" in body and body["role"] in ("user", "admin"): u.role = body["role"]
    if "is_active" in body: u.is_active = bool(body["is_active"])
    db.commit(); return {"ok": True}


def add_company(body: dict, db: Session):
    from app.services import ingest_service as ing
    c = ing.add_company(db, body["name"], body.get("website"), body.get("careers_url"), body.get("kvk")); db.commit()
    return {"id": c.id, "name": c.name}


def delete_company(cid: int, db: Session):
    c = db.get(Company, cid)
    if c: db.delete(c); db.commit()


def source_health(db: Session):
    by_ats = [dict(r) for r in db.execute(text("""SELECT coalesce(c.ats, 'unknown') AS ats, count(*) AS companies, count(*) FILTER (WHERE c.fail_count >= 3) AS failing,
        coalesce(sum((SELECT count(*) FROM jobs j WHERE j.company_id = c.id AND j.status = 'open')), 0) AS open_jobs FROM companies c GROUP BY 1 ORDER BY companies DESC""")).mappings()]
    tot = db.execute(text("""SELECT count(*) AS companies, count(*) FILTER (WHERE last_scan IS NULL) AS never_scanned, count(*) FILTER (WHERE fail_count >= 3) AS failing,
        count(*) FILTER (WHERE last_scan < now() - interval '14 days') AS stale FROM companies""")).mappings().one()
    failing = [dict(r) for r in db.execute(text("""SELECT id, name, ats, fail_count, last_scan, scan_note FROM companies WHERE fail_count >= 3 ORDER BY fail_count DESC, last_scan LIMIT 30""")).mappings()]
    return {"totals": dict(tot), "by_ats": by_ats, "failing": failing}


def filters(db: Session):
    rows = lambda sql: [dict(value=r[0], n=r[1]) for r in db.execute(text(sql)) if r[0]]
    return {"companies": {"country": rows("SELECT country, count(*) FROM companies GROUP BY 1 ORDER BY 2 DESC"),
                          "city": rows("SELECT city, count(*) FROM companies WHERE city IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 60"),
                          "source": rows("SELECT CASE WHEN source LIKE 'board:%' THEN source ELSE 'site' END, count(*) FROM companies GROUP BY 1 ORDER BY 2 DESC")},
            "jobs": {"country": rows("SELECT cc, count(*) FROM jobs, unnest(countries) cc WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"),
                     "city": rows("SELECT city, count(*) FROM jobs WHERE status='open' AND city IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 60"),
                     "sector": rows("SELECT sector, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"),
                     "work_mode": rows("SELECT work_mode, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"),
                     "source": rows("SELECT CASE WHEN source LIKE 'board:%' THEN source ELSE 'site' END, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC")}}


def list_companies(q: str | None = None, status: str | None = None, country: str | None = None, city: str | None = None, source: str | None = None, sort: str = 'name', page: int = 1, limit: int = 25, *, db: Session):
    if sort not in CO_SORT: raise AppError(400, f"sort must be one of {sorted(CO_SORT)}")
    limit = max(1, min(limit, 100)); where, a = _co_where(q, status, country, city, source)
    total = db.execute(text(f"SELECT count(*) FROM companies c WHERE {where}"), a).scalar()
    rows = db.execute(text(f"""SELECT * FROM (SELECT c.id, c.name, c.website, c.careers_url, c.ats, c.city, c.country, c.source, c.last_scan, c.next_scan, c.scan_note, c.fail_count, c.notes,
        (SELECT count(*) FROM jobs j WHERE j.company_id = c.id AND j.status = 'open') open_jobs FROM companies c WHERE {where}) t ORDER BY {CO_SORT[sort]} LIMIT :l OFFSET :o"""),
        {**a, "l": limit, "o": (max(page, 1) - 1) * limit}).mappings().all()
    return {"items": [dict(r) for r in rows], "total": total, "page": page, "limit": limit}


def patch_company(cid: int, body: CompanyPatch, db: Session):
    c = db.get(Company, cid)
    if not c: raise AppError(404)
    if body.name is not None:
        n = body.name.strip()
        if not n: raise AppError(400, "name cannot be empty")
        if n != c.name and db.scalar(select(Company.id).where(Company.name == n)): raise AppError(409, "a company with that name already exists")
        c.name = n
    if body.website is not None: c.website = _url(body.website)
    if body.notes is not None: c.notes = body.notes.strip() or None
    if body.careers_url is not None and _url(body.careers_url) != c.careers_url:
        c.careers_url = _url(body.careers_url); c.ats = c.ats_slug = c.resolved_via = None; c.next_scan = None; c.fail_count = 0
    db.commit(); return {"ok": True}


def scan_one(cid: int, db: Session):
    c = db.get(Company, cid)
    if not c: raise AppError(404)
    c.next_scan = None; db.commit()
    t = task_service.enqueue(db, "scan_company", {"id": cid}); return {"task_id": t.id}


def bulk_companies(body: BulkCompanies, db: Session):
    from urllib.parse import urlparse
    from app.services import ingest_service as ing
    added, existing, bad = 0, 0, []
    for raw in body.text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"): continue
        parts = [x.strip() for x in _re.split(r"\s*[|,;\t]\s*", line, maxsplit=1)]
        name, site = (parts[0], parts[1] if len(parts) > 1 else None)
        if _re.match(r"^(https?://)?[\w-]+(\.[\w-]+)+(/.*)?$", name) and not site:                     # just a website: derive the name from the domain
            site, host = name, urlparse(_url(name)).netloc.lower().removeprefix("www.")
            name = host.split(".")[-2].capitalize() if host.count(".") else host
        if not name or len(name) > 200: bad.append(line[:60]); continue
        before = db.scalar(select(Company.id).where(Company.name == name))
        ing.add_company(db, name, website=_url(site), source="manual")
        existing += bool(before); added += not before
    db.commit()
    task = task_service.enqueue(db, "scan_unscanned").id if body.scan and added else None
    return {"added": added, "already_known": existing, "ignored": bad, "scan_task_id": task}


def list_jobs(q: str | None = None, status: str | None = 'open', domain: str | None = None, company_id: int | None = None, older_than_days: int | None = None, country: str | None = None, city: str | None = None, sector: str | None = None, work_mode: str | None = None, source: str | None = None, sort: str = 'newest', page: int = 1, limit: int = 25, *, db: Session):
    if sort not in JOB_SORT: raise AppError(400, f"sort must be one of {sorted(JOB_SORT)}")
    limit = max(1, min(limit, 100)); where, a = _job_where(q, status, domain, company_id, older_than_days, country=country, city=city, sector=sector, work_mode=work_mode, source=source)
    base = f"FROM jobs j JOIN companies c ON c.id = j.company_id WHERE {where}"
    total = db.execute(text(f"SELECT count(*) {base}"), a).scalar()
    rows = db.execute(text(f"""SELECT j.id, j.title, j.url, j.location, j.city, j.country, j.countries, j.work_mode, j.sector, j.source, j.status, j.domain, j.job_type, j.posted_at, j.first_seen, j.last_seen, c.id company_id, c.name company,
        (SELECT count(*) FROM user_jobs u WHERE u.job_id = j.id) saved_by {base} ORDER BY {JOB_SORT[sort]} LIMIT :l OFFSET :o"""), {**a, "l": limit, "o": (max(page, 1) - 1) * limit}).mappings().all()
    return {"items": [dict(r) for r in rows], "total": total, "page": page, "limit": limit}


def jobs_bulk(body: JobBulk, user: User, db: Session):
    if body.action not in ("delete", "expire", "reopen"): raise AppError(400, "action must be delete, expire or reopen")
    if body.action == "delete" and user.role != "admin": raise AppError(403, "only an admin can delete jobs")
    if body.all_matching:
        if not body.confirm: raise AppError(400, "this changes every matching job: send confirm=true")
        where, a = _job_where(body.q, body.status, body.domain, body.company_id, body.older_than_days,
                              country=body.country, city=body.city, sector=body.sector, work_mode=body.work_mode, source=body.source)
        ids = [r[0] for r in db.execute(text(f"SELECT j.id FROM jobs j JOIN companies c ON c.id = j.company_id WHERE {where}"), a)]
    else: ids = body.ids[:5000]
    if not ids: return {"changed": 0}
    if body.action == "delete": n = db.execute(text("DELETE FROM jobs WHERE id = ANY(:i)"), {"i": ids}).rowcount
    else: n = db.execute(text("UPDATE jobs SET status = :s WHERE id = ANY(:i)"), {"s": "expired" if body.action == "expire" else "open", "i": ids}).rowcount
    db.commit(); return {"changed": n}


def cancel_task(tid: int, db: Session):
    import datetime as dt
    t = db.get(Task, tid)
    if not t: raise AppError(404)
    if t.status in ("queued", "running", "paused"):
        t.status, t.error, t.finished_at = "failed", task_service.STOPPED, dt.datetime.now(dt.timezone.utc); db.commit()
    return {"ok": True, "status": t.status}


def pause_task(tid: int, db: Session):
    t = db.get(Task, tid)
    if not t: raise AppError(404)
    if t.status == "running": t.status = "paused"; db.commit()
    return {"ok": True, "status": t.status}


def resume_task(tid: int, db: Session):
    t = db.get(Task, tid)
    if not t: raise AppError(404)
    if t.status == "paused": t.status = "running"; db.commit()
    return {"ok": True, "status": t.status}


def clear_tasks(db: Session):
    n = db.execute(text("DELETE FROM tasks WHERE status IN ('done', 'failed')")).rowcount; db.commit(); return {"removed": n}


def export_csv(what: str, db: Session):
    """The CSV, row by row."""
    if what == "jobs":
        sql = "SELECT j.id, c.name company, j.title, j.domain, j.job_type, j.location, j.city, j.status, j.posted_at, j.first_seen, j.last_seen, j.url FROM jobs j JOIN companies c ON c.id = j.company_id ORDER BY j.id"
    elif what == "companies":
        sql = "SELECT id, name, website, careers_url, ats, ats_slug, city, source, sponsor_status, last_scan, next_scan, fail_count, scan_note FROM companies ORDER BY id"
    else: raise AppError(404, "export jobs or companies")
    def rows():
        res = db.execute(text(sql)); buf = io.StringIO(); w = csv.writer(buf); w.writerow(res.keys()); yield buf.getvalue()
        for r in res:
            buf.seek(0); buf.truncate(); w.writerow(["" if v is None else str(v) for v in r]); yield buf.getvalue()
    return rows()
