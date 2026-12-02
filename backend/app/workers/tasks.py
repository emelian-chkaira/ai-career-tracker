"""Task implementations executed by the worker process."""

import datetime as dt
import logging
import re
import threading
import time
from concurrent.futures import ThreadPoolExecutor

from app.core.config import settings
from app.core.db import SessionLocal
from app.crawler import clusters, discovery, free_discovery, nl, seed, wikidata
from app.models import Company, Task
from app.repositories import crawl as crawl_repo
from app.repositories import sponsors as sponsors_repo
from app.services import ingest_service as ing
from app.services import task_service

log = logging.getLogger("worker")
PW_SLOTS = threading.Semaphore(settings.browser_slots)


def _scan_one(cid: int) -> int:
    with SessionLocal() as db:
        new = ing.scan_company(db, cid)  # headless-browser concurrency is already capped inside discovery.render_scan
        try:
            ing.fill_missing_dates(
                db, cid
            )  # listings often leave the date out; the posting's own page usually states it
        except Exception as e:
            log.warning("dates %s failed: %s", cid, e)
            db.rollback()
        return new


_halt: set[int] = set()


def _halted(t) -> bool:
    """Threaded tasks: True once the task was stopped (then every remaining item is skipped); waits while it is paused."""
    if t.id in _halt:
        return True
    try:
        task_service.gate(t.id)
        return False
    except task_service.TaskStopped:
        _halt.add(t.id)
        return True


def _after_threads(t):
    if t.id in _halt:
        _halt.discard(t.id)
        raise task_service.TaskStopped(task_service.STOPPED)


def scan_ids(t: Task, db, ids: list[int]):
    state = {"done": 0, "new_jobs": 0}
    from app.services import perf_service

    perf = perf_service.current()
    if perf["ats_first"] and ids:  # employers with a job-system feed answer in a second: do them first
        fast = crawl_repo.ids_with_job_system(db, ids)
        ids = sorted(ids, key=lambda i: i not in fast)
    task_service.progress(db, t, total=len(ids), done=0, new_jobs=0)

    def one(cid):
        if state.get("stop"):
            return
        try:
            task_service.gate(t.id)  # paused: wait here; stopped: skip the rest
        except task_service.TaskStopped:
            state["stop"] = True
            return
        try:
            state["new_jobs"] += _scan_one(cid)
        except Exception as e:
            log.warning("scan %s failed: %s", cid, e)
        state["done"] += 1
        if state["done"] % 10 == 0:
            with SessionLocal() as d2:
                tt = d2.get(Task, t.id)
                tt.progress = {**(tt.progress or {}), **{k: v for k, v in state.items() if k != "stop"}}
                d2.commit()

    with ThreadPoolExecutor(perf["scan_threads"]) as ex:
        list(ex.map(one, ids))
    if state.get("stop"):
        raise task_service.TaskStopped(task_service.STOPPED)
    task_service.progress(db, t, **{k: v for k, v in state.items() if k != "stop"})


def scan_all(t, db, unscanned=False, due=False):
    scan_ids(
        t,
        db,
        crawl_repo.readable_ids(db, unscanned=unscanned, due_before=dt.datetime.now(dt.UTC) if due else None),
    )


def scan_company(t, db):
    scan_ids(t, db, [int(t.payload["id"])])


def discover(t, db):
    logs = []

    def add(src, items):
        n = 0
        for name, site in items:
            if not name or re.fullmatch(r"Q\d+", name):
                continue
            if not crawl_repo.company_exists(db, name):
                n += 1
            ing.add_company(db, name, website=site)
        db.commit()
        logs.append(f"{src}: {len(items)} found, {n} new")
        task_service.progress(db, t, log=logs)

    for n in seed.SEED + nl.TECH_COMPANIES:
        ing.add_company(db, n)
    for n, w, _k in clusters.all_companies():
        ing.add_company(db, n, website=w)
    db.commit()
    for src, fn in (
        ("European Tech Map", lambda: free_discovery.europeantechmap(lambda m: None)),
        ("OpenStreetMap (NL offices)", free_discovery.overpass_companies),
        ("Wikipedia categories", free_discovery.wikipedia_categories),
        ("Wikidata", wikidata.fetch),
    ):
        try:
            add(src, fn())
        except Exception as e:
            logs.append(f"{src}: failed ({e})")
            task_service.progress(db, t, log=logs)
    try:
        items = free_discovery.overpass_cities(lambda m: task_service.progress(db, t, log=logs + [m]))
        for name, site, city, addr, _kind in items:
            ing.add_company(db, name, website=site, city=city, address=addr, source="openstreetmap")
        db.commit()
        logs.append(f"OpenStreetMap by city: {len(items)} found")
    except Exception as e:
        logs.append(f"OpenStreetMap by city failed ({e})")
    task_service.progress(db, t, log=logs)


def discover_country(t, db):
    """Find employers in one country (payload {"country": "DE"}): European Tech Map, OpenStreetMap offices in its big cities, Wikipedia.
    New companies get that country, so their postings are kept once the country is in the crawl list."""
    from app.crawler import places

    code = str((t.payload or {}).get("country", "")).upper()
    if code not in places.COUNTRIES:
        raise ValueError(f"unknown country {code!r}")
    name, _alts, cities = places.COUNTRIES[code]
    logs = []

    def add(src, items):
        n = 0
        for it in items:
            nm, site, city = (it + (None,))[:3]
            if not nm or re.fullmatch(r"Q\d+", nm):
                continue
            new = not crawl_repo.company_exists(db, nm)
            c = ing.add_company(db, nm, website=site, city=city, source=f"{src} ({code})"[:60])
            if new:
                n += 1
                if src != "Wikipedia":
                    c.country = code  # located in that country (map or country listing); a text search is not proof
        db.commit()
        logs.append(f"{src}: {len(items)} found, {n} new")
        task_service.progress(db, t, country=code, log=logs)

    srcs = []
    if code in places.REGIONS["europe"][1]:
        srcs.append(
            ("European Tech Map", lambda: free_discovery.europeantechmap(None, 25, name.lower().replace(" ", "-")))
        )
    srcs += [
        (
            "OpenStreetMap offices",
            lambda: free_discovery.overpass_offices(
                [c.title() for c in cities[:12]], lambda m: task_service.progress(db, t, country=code, log=logs + [m])
            ),
        ),
        ("Wikipedia", lambda: free_discovery.wikipedia_country(name)),
    ]
    for src, fn in srcs:
        try:
            add(src, fn())
        except Exception as e:
            logs.append(f"{src}: failed ({e})")
            task_service.progress(db, t, country=code, log=logs)


def board_search(t, db):
    """EXPERIMENTAL: search LinkedIn / Indeed / Glassdoor / Bayt (services/boards_service.py).
    Payload (all optional): {"sites": [...], "terms": [...], "countries": [...]}; empty parts come from settings, users' preferences and the crawl countries."""
    from app.crawler import boards
    from app.services import boards_service as bs

    pl = t.payload or {}
    p = bs.plan(db, pl.get("sites"), pl.get("terms"), pl.get("countries"))
    if not p["sites"]:
        raise ValueError("no job boards switched on (set CAREERS_BOARD_SITES, e.g. linkedin,indeed)")
    if not boards.available():
        raise ValueError("JobSpy is not installed: pip install -r requirements-boards.txt")
    task_service.progress(
        db,
        t,
        done=0,
        total=len(p["searches"]),
        plan={"terms": [x["term"] for x in p["terms"]], "countries": p["countries"], "sites": p["sites"]},
    )

    def report(**kw):
        return task_service.progress(
            db,
            t,
            plan={"terms": [x["term"] for x in p["terms"]], "countries": p["countries"], "sites": p["sites"]},
            **kw,
        )

    bs.run(
        db, p, progress=report, on_step=report
    )  # on_step: what it is asking which board right now (and where pause/stop apply)


def dedupe_jobs(t, db):
    """Merge duplicate jobs (one role, one job) and fix link-label titles. Also runs by itself once a day."""
    from app.services import maintenance_service as maint

    r = maint.collapse_duplicates(db, progress=lambda **kw: task_service.progress(db, t, **kw))
    task_service.progress(db, t, **r)


def logos(t, db):
    ids = crawl_repo.ids_missing_logo_or_text(db)
    task_service.progress(db, t, total=len(ids), done=0)

    def one(i):
        if _halted(t):
            return
        with SessionLocal() as d:
            ing.ensure_logo(d, d.get(Company, i))
            d.commit()

    with ThreadPoolExecutor(6) as ex:
        list(ex.map(one, ids))
    _after_threads(t)
    task_service.progress(db, t, done=len(ids))


def live_search(t, db, budget=90):
    """Real-time search: related companies first (sector lists, sponsor register, Wikipedia), then read their own career pages right now."""
    q = t.payload["q"]
    t0 = time.time()
    task_service.progress(db, t, stage="finding companies", done=0, total=0, new_jobs=0)
    pri: list[int] = []
    cl = clusters.clusters_for(q)
    for k in cl[:4]:
        for e in clusters.C[k][1]:
            n, w = clusters.parse(e)
            pri.append(ing.add_company(db, n, website=w).id)
    words = [
        w
        for w in re.findall(r"[a-z0-9]{4,}", q.lower())
        if w not in ("developer", "engineer", "senior", "junior", "intern", "internship", "software")
    ]
    from app.crawler.text import norm

    for w in words[:3]:
        pri += crawl_repo.company_ids_named_like(db, w)
        for s in sponsors_repo.name_contains(db, norm(w)):
            pri.append(ing.add_company(db, s.name, kvk=s.kvk).id)
    try:
        for name, site in free_discovery.wikipedia_search(q):
            pri.append(ing.add_company(db, name, website=site).id)
    except Exception:
        pass
    db.commit()
    import datetime as dt

    cut = dt.datetime.now(dt.UTC) - dt.timedelta(minutes=30)
    rest = crawl_repo.ids_least_recently_read(db)
    order = list(dict.fromkeys(pri + rest))
    fresh = {i for i, ls in crawl_repo.last_scans(db) if ls and ls > cut}
    todo = [i for i in order if i not in fresh][:400]
    task_service.progress(db, t, stage="reading company career sites", total=len(todo))
    state = {"done": 0, "new_jobs": 0}

    def one(cid):
        if _halted(t):
            return
        if time.time() - t0 > budget:
            return
        try:
            state["new_jobs"] += _scan_one(cid)
        except Exception:
            pass
        state["done"] += 1

    with ThreadPoolExecutor(8) as ex:
        list(ex.map(one, todo))
    _after_threads(t)
    task_service.progress(db, t, stage="done", **state)


def census(t, db, ats_list=None):
    """Discover companies through the ATS platforms they use (crt.sh hostnames -> public ATS API -> keep NL tech employers)."""
    from app.crawler import ats_census

    ats_list = ats_list or list(ats_census.DOMAINS)
    known = crawl_repo.known_job_systems(db)
    names = crawl_repo.company_names_lower(db)
    work = []
    for ats in ats_list:
        slugs = set()
        for dom in ats_census.DOMAINS[ats]:
            slugs |= ats_census.crt_slugs(dom)
        fresh = [(ats, s) for s in sorted(slugs) if (ats, s) not in known and ats_census.pretty(s).lower() not in names]
        work += fresh
        task_service.progress(
            db, t, log=(t.progress or {}).get("log", []) + [f"{ats}: {len(slugs)} hostnames, {len(fresh)} unknown"]
        )
    state = {"total": len(work), "done": 0, "kept": 0, "new_jobs": 0}
    task_service.progress(db, t, **state)

    def one(item):
        if _halted(t):
            return
        ats, slug = item
        try:
            jobs = discovery.ADAPTERS[ats](slug)
            if jobs:
                with SessionLocal() as d2:
                    name = ats_census.pretty(slug)
                    if ats == "recruitee":
                        d = discovery.get(f"https://{slug}.recruitee.com/api/offers/", True, False) or {}
                        cn = next((o.get("company_name") for o in d.get("offers", []) if o.get("company_name")), None)
                        if cn:
                            name = cn.strip()
                    c = ing.add_company(d2, name, source=f"census:{ats}")
                    c.ats, c.ats_slug, c.resolved_via = ats, slug, "census"
                    n = ing.store_jobs(d2, c, jobs)
                    tech = crawl_repo.count_tech(d2, c.id)
                    if not tech:
                        d2.delete(c)
                        d2.commit()
                    else:
                        c.last_scan = ing.now()
                        c.scan_note = f"census {ats} ({n} postings)"
                        c.next_scan = ing.now() + dt.timedelta(hours=12)
                        d2.commit()
                        state["kept"] += 1
                        state["new_jobs"] += n
        except Exception as e:
            log.warning("census %s/%s: %s", ats, slug, e)
        state["done"] += 1
        if state["done"] % 25 == 0:
            with SessionLocal() as d3:
                task_service.progress(d3, d3.get(Task, t.id), **state)

    with ThreadPoolExecutor(12) as ex:
        list(ex.map(one, work))
    _after_threads(t)
    task_service.progress(db, t, **state)


def broad_sources(t, db):
    """Wider open-data sweep: Wikidata by IT-industry subtree, OSM by tech-sounding names nationwide."""
    from app.crawler import deep_discovery

    logs = []
    for src, fn in (
        ("Wikidata IT-industry subtree", deep_discovery.wikidata_industry),
        ("OpenStreetMap tech names", deep_discovery.osm_names),
        ("Wikidata NL HQ by city", deep_discovery.wikidata_by_region),
        ("Wikipedia deep categories", deep_discovery.wikipedia_deep),
    ):
        try:
            items = fn()
            n = 0
            for name, site in items:
                if not name or re.fullmatch(r"Q\d+", name):
                    continue
                if not crawl_repo.company_exists(db, name):
                    n += 1
                ing.add_company(db, name, website=site, source=src[:60])
            db.commit()
            logs.append(f"{src}: {len(items)} found, {n} new")
        except Exception as e:
            logs.append(f"{src}: failed ({e})")
        task_service.progress(db, t, log=logs)


def internships(t, db):
    """Internship-focused sweep: read every company's student/stage/graduate pages (wide path list + werkenbij/careers/jobs subdomains)."""
    ids = crawl_repo.ids_for_student_pages(db)
    state = {"total": len(ids), "done": 0, "new_jobs": 0, "new_internships": 0, "companies_with_new": 0}
    task_service.progress(db, t, **state)

    def one(cid):
        if _halted(t):
            return
        try:
            with SessionLocal() as d2:
                c = d2.get(Company, cid)
                have = crawl_repo.job_urls(d2, cid)
                found = discovery.scan_student_pages(c.website, "", "", have)
                if found:
                    before = crawl_repo.count_student_jobs(d2, cid)
                    n = ing.store_jobs(d2, c, found, expire=False)
                    d2.commit()
                    if n:
                        state["new_jobs"] += n
                        state["companies_with_new"] += 1
                        state["new_internships"] += max(0, crawl_repo.count_student_jobs(d2, cid) - before)
        except Exception as e:
            log.warning("internships %s: %s", cid, e)
        state["done"] += 1
        if state["done"] % 20 == 0:
            with SessionLocal() as d3:
                task_service.progress(d3, d3.get(Task, t.id), **state)

    with ThreadPoolExecutor(10) as ex:
        list(ex.map(one, ids))
    _after_threads(t)
    task_service.progress(db, t, **state)


def mail_sync(t: Task, db):
    """Read one connected mailbox (read-only), classify the job e-mails and store the extracted facts. Runs with the owner's AI settings."""
    import uuid

    from app.core.secretbox import unseal
    from app.models import MailAccount, UserAiSettings
    from app.services import llm_service, mail_classifier

    p = t.payload or {}
    uid = uuid.UUID(p["user_id"])
    acc = db.get(MailAccount, p["account_id"])
    if not acc or acc.user_id != uid:
        raise RuntimeError("mailbox not found")
    s = db.get(UserAiSettings, uid)
    cfg = llm_service.Cfg(s.provider, s.model, s.base_url, unseal(s.api_key_enc)) if s else llm_service.Cfg()
    try:
        task_service.progress(db, t, phase="reading mailbox")
        days = int(p.get("days") or acc.days_back)
        from app.services import gmail_service

        mails = gmail_service.fetch(unseal(acc.secret_enc) or "", days=days)
        task_service.progress(db, t, phase="analysing", total=len(mails))
        stats = mail_classifier.process(
            db,
            uid,
            cfg,
            mails,
            account_id=acc.id,
            progress=lambda **k: task_service.progress(db, t, **k),
            auto_apply=(0.9 if p.get("auto_apply") else None),
        )
        import datetime as _dt

        acc.last_sync_at, acc.last_error = _dt.datetime.now(_dt.UTC), None
        db.commit()
        if p.get("auto_archive"):  # the e-mails that moved the pipeline leave the Gmail inbox too
            from app.repositories import mail as mail_repo

            moved = mail_repo.auto_applied_not_archived(db, uid)
            try:
                stats["archived"] = mail_classifier.archive_in_gmail(db, uid, moved)["archived"]
            except Exception as e:  # a refused archive must not fail the sync that already worked
                stats["archive_error"] = str(e)[:200]
            db.commit()
        task_service.progress(db, t, phase="done", **stats)
    except Exception as e:
        db.rollback()
        acc = db.get(MailAccount, p["account_id"])
        if acc:
            acc.last_error = str(e)[:300]
            db.commit()
        raise


def tailor_cv(t, db):
    """Followed job -> AI-tailored CV -> new resume in Reactive Resume (queued by tailor_service.queue_if_auto)."""
    from app.services import tailor_service

    task_service.progress(db, t, stage=tailor_service.run_queued(db, t.payload["user_id"], int(t.payload["job_id"])))
