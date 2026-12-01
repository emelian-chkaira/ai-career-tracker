"""Numbers the Crawler page shows: totals, per-step counts, recent activity, health and filter options."""

from sqlalchemy import text
from sqlalchemy.orm import Session

from app.repositories.maintenance import SAVED, past_age_limit


def _one(db: Session, sql: str, **params):
    return db.execute(text(sql), params).scalar()


def _pairs(db: Session, sql: str, key: str) -> list[dict]:
    return [{key: r[0], "n": r[1]} for r in db.execute(text(sql))]


def totals(db: Session) -> dict:
    q = {
        "users": "SELECT count(*) FROM users",
        "companies": "SELECT count(*) FROM companies",
        "companies_scanned": "SELECT count(*) FROM companies WHERE last_scan IS NOT NULL",
        "companies_with_jobs": "SELECT count(DISTINCT company_id) FROM jobs WHERE status='open'",
        "open_jobs": "SELECT count(*) FROM jobs WHERE status='open'",
        "embedded_jobs": "SELECT count(*) FROM jobs WHERE embedding IS NOT NULL",
        "sponsors": "SELECT count(*) FROM sponsors",
        "saved_searches": "SELECT count(*) FROM saved_searches",
        "emails_pending": "SELECT count(*) FROM email_outbox WHERE status='pending'",
    }
    return {name: _one(db, sql) for name, sql in q.items()}


def scan_outcomes(db: Session) -> list[dict]:
    return _pairs(
        db,
        "SELECT split_part(scan_note,' (',1) n, count(*) FROM companies WHERE last_scan IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 12",
        "note",
    )


def last_task(db: Session, kinds: list[str]) -> dict | None:
    r = db.execute(
        text("SELECT kind, status, finished_at, created_at FROM tasks WHERE kind = ANY(:k) ORDER BY id DESC LIMIT 1"),
        {"k": kinds},
    ).first()
    return {"kind": r[0], "status": r[1], "at": (r[2] or r[3]).isoformat() if (r[2] or r[3]) else None} if r else None


def discover_step(db: Session) -> dict:
    return {
        "companies": _one(db, "SELECT count(*) FROM companies"),
        "by_source": _pairs(
            db,
            "SELECT coalesce(split_part(source,' (',1),'seed list'), count(*) FROM companies GROUP BY 1 ORDER BY 2 DESC LIMIT 6",
            "source",
        ),
    }


def locate_step(db: Session) -> dict:
    return {
        "with_careers_page": _one(
            db, "SELECT count(*) FROM companies WHERE careers_url IS NOT NULL OR ats_slug IS NOT NULL"
        ),
        "with_job_system": _one(db, "SELECT count(*) FROM companies WHERE ats IS NOT NULL AND ats NOT LIKE 'board:%'"),
        "not_found": _one(db, "SELECT count(*) FROM companies WHERE scan_note ILIKE '%not found%'"),
        "never_visited": _one(db, "SELECT count(*) FROM companies WHERE last_scan IS NULL"),
    }


def read_step(db: Session) -> dict:
    return {
        "visited_hour": _one(db, "SELECT count(*) FROM companies WHERE last_scan > now() - interval '1 hour'"),
        "visited_day": _one(db, "SELECT count(*) FROM companies WHERE last_scan > now() - interval '1 day'"),
        "due": _one(
            db,
            "SELECT count(*) FROM companies WHERE (website IS NOT NULL OR ats_slug IS NOT NULL) AND (next_scan IS NULL OR next_scan <= now())",
        ),
    }


def understand_step(db: Session) -> dict:
    return {
        "open_jobs": _one(db, "SELECT count(*) FROM jobs WHERE status='open'"),
        "embedded": _one(db, "SELECT count(*) FROM jobs WHERE status='open' AND embedding IS NOT NULL"),
        "by_sector": _pairs(
            db, "SELECT sector, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC LIMIT 6", "key"
        ),
        "by_mode": _pairs(
            db, "SELECT work_mode, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC", "key"
        ),
    }


def keep_step(db: Session) -> dict:
    return {
        "new_day": _one(db, "SELECT count(*) FROM jobs WHERE first_seen > now() - interval '1 day'"),
        "expired_day": _one(
            db, "SELECT count(*) FROM jobs WHERE status='expired' AND last_seen > now() - interval '1 day'"
        ),
    }


def notify_step(db: Session) -> dict:
    return {
        "saved_searches": _one(db, "SELECT count(*) FROM saved_searches"),
        "alerts_day": _one(db, "SELECT count(*) FROM notifications WHERE created_at > now() - interval '1 day'"),
        "emails_pending": _one(db, "SELECT count(*) FROM email_outbox WHERE status='pending'"),
    }


def board_jobs(db: Session) -> int:
    return _one(db, "SELECT count(*) FROM jobs WHERE status='open' AND source LIKE 'board:%'")


def worker_activity(db: Session) -> dict:
    """What the workers did lately and what is still waiting."""
    scannable = (
        "FROM companies WHERE (website IS NOT NULL OR ats_slug IS NOT NULL) AND coalesce(ats,'') NOT LIKE 'board:%'"
    )
    return {
        "per_min": [
            {"t": r[0].isoformat(), "n": r[1]}
            for r in db.execute(
                text(
                    "SELECT date_trunc('minute', last_scan) m, count(*) FROM companies WHERE last_scan > now() - interval '30 minutes' GROUP BY 1 ORDER BY 1"
                )
            )
        ],
        "recent": [
            {"name": r[0], "ats": r[1], "note": r[2], "at": r[3].isoformat()}
            for r in db.execute(
                text(
                    "SELECT name, ats, scan_note, last_scan FROM companies WHERE last_scan IS NOT NULL ORDER BY last_scan DESC LIMIT 15"
                )
            )
        ],
        "idle_seconds": _one(db, "SELECT extract(epoch FROM now() - max(last_scan)) FROM companies"),
        "total": _one(db, f"SELECT count(*) {scannable}"),
        "due": _one(db, f"SELECT count(*) {scannable} AND (next_scan IS NULL OR next_scan <= now())"),
        "last_10_minutes": _one(db, "SELECT count(*) FROM companies WHERE last_scan > now() - interval '10 minutes'"),
        "running_tasks": [
            {"id": r[0], "kind": r[1], "started_at": r[2].isoformat() if r[2] else None, "progress": r[3]}
            for r in db.execute(
                text(
                    "SELECT id, kind, started_at, progress FROM tasks WHERE status='running' ORDER BY started_at DESC LIMIT 5"
                )
            )
        ],
        "open_jobs": _one(db, "SELECT count(*) FROM jobs WHERE status='open'"),
        "new_jobs_hour": _one(db, "SELECT count(*) FROM jobs WHERE first_seen > now() - interval '1 hour'"),
        "saved_careers_pages": _one(db, "SELECT count(*) FROM companies WHERE careers_url IS NOT NULL"),
    }


def stored_job_breakdown(db: Session) -> dict:
    """Open jobs per field, country, age and domain (the storage settings show what each choice would remove)."""
    ages = ", ".join(f"count(*) FILTER (WHERE {past_age_limit(str(d))} AND {SAVED})" for d in (10, 30, 90, 180))
    return {
        "by_sector": dict(
            db.execute(text("SELECT sector, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC")).all()
        ),
        "by_country": dict(
            db.execute(
                text(
                    "SELECT cc, count(*) FROM jobs, unnest(countries) cc WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"
                )
            ).all()
        ),
        "by_age": dict(
            zip(
                ("older_10", "older_30", "older_90", "older_180", "undated", "open"),
                db.execute(
                    text(
                        f"SELECT {ages}, count(*) FILTER (WHERE posted_at IS NULL), count(*) FROM jobs WHERE status='open'"
                    )
                ).one(),
                strict=True,
            )
        ),
        "by_domain": {
            (r[0] or "unclassified"): r[1]
            for r in db.execute(
                text("SELECT domain, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC")
            )
        },
    }


def source_health(db: Session) -> dict:
    by_ats = [
        dict(r)
        for r in db.execute(
            text("""SELECT coalesce(c.ats, 'unknown') AS ats, count(*) AS companies, count(*) FILTER (WHERE c.fail_count >= 3) AS failing,
        coalesce(sum((SELECT count(*) FROM jobs j WHERE j.company_id = c.id AND j.status = 'open')), 0) AS open_jobs FROM companies c GROUP BY 1 ORDER BY companies DESC""")
        ).mappings()
    ]
    totals_row = (
        db.execute(
            text("""SELECT count(*) AS companies, count(*) FILTER (WHERE last_scan IS NULL) AS never_scanned, count(*) FILTER (WHERE fail_count >= 3) AS failing,
        count(*) FILTER (WHERE last_scan < now() - interval '14 days') AS stale FROM companies""")
        )
        .mappings()
        .one()
    )
    failing = [
        dict(r)
        for r in db.execute(
            text(
                """SELECT id, name, ats, fail_count, last_scan, scan_note FROM companies WHERE fail_count >= 3 ORDER BY fail_count DESC, last_scan LIMIT 30"""
            )
        ).mappings()
    ]
    return {"totals": dict(totals_row), "by_ats": by_ats, "failing": failing}


def filter_options(db: Session) -> dict:
    def rows(sql):
        return [x for x in _pairs(db, sql, "value") if x["value"]]

    site = "CASE WHEN source LIKE 'board:%' THEN source ELSE 'site' END"
    return {
        "companies": {
            "country": rows("SELECT country, count(*) FROM companies GROUP BY 1 ORDER BY 2 DESC"),
            "city": rows(
                "SELECT city, count(*) FROM companies WHERE city IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 60"
            ),
            "source": rows(f"SELECT {site}, count(*) FROM companies GROUP BY 1 ORDER BY 2 DESC"),
        },
        "jobs": {
            "country": rows(
                "SELECT cc, count(*) FROM jobs, unnest(countries) cc WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"
            ),
            "city": rows(
                "SELECT city, count(*) FROM jobs WHERE status='open' AND city IS NOT NULL GROUP BY 1 ORDER BY 2 DESC LIMIT 60"
            ),
            "sector": rows("SELECT sector, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"),
            "work_mode": rows("SELECT work_mode, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"),
            "source": rows(f"SELECT {site}, count(*) FROM jobs WHERE status='open' GROUP BY 1 ORDER BY 2 DESC"),
        },
    }


# ------------------------------------------------------------------ coverage per country (what a user waiting for jobs sees)
def open_jobs_per_country(db: Session, codes: list[str]) -> dict:
    return dict(
        db.execute(
            text("SELECT cc, count(*) FROM jobs, unnest(countries) cc WHERE status='open' AND cc = ANY(:c) GROUP BY 1"),
            {"c": codes},
        ).all()
    )


def employers_per_country(db: Session, codes: list[str]):
    """(country, known employers, employers still to read)."""
    return db.execute(
        text(
            "SELECT country, count(*), count(*) FILTER (WHERE last_scan IS NULL AND (website IS NOT NULL OR ats_slug IS NOT NULL)) "
            "FROM companies WHERE country = ANY(:c) GROUP BY 1"
        ),
        {"c": codes},
    ).all()


def countries_being_searched(db: Session) -> dict:
    return {
        r[0]: r[1]
        for r in db.execute(
            text(
                "SELECT payload->>'country', status FROM tasks WHERE kind='discover_country' AND status IN ('queued','running')"
            )
        ).all()
    }


def searched_recently(db: Session, code: str, since) -> bool:
    return bool(
        db.execute(
            text(
                "SELECT 1 FROM tasks WHERE kind='discover_country' AND payload->>'country' = :c AND (status IN ('queued','running') OR finished_at > :since) LIMIT 1"
            ),
            {"c": code, "since": since},
        ).first()
    )


# ------------------------------------------------------------------ command line summary
def job_summary(db: Session) -> dict:
    def one(sql):
        return db.execute(text(sql)).scalar()

    return {
        "companies": one("select count(*) from companies"),
        "jobs_open": one("select count(*) from jobs where status='open'"),
        "jobs_expired": one("select count(*) from jobs where status='expired'"),
        "by_domain": {
            r[0] or "unclassified": r[1]
            for r in db.execute(
                text("select domain, count(*) from jobs where status='open' group by 1 order by 2 desc")
            )
        },
    }
