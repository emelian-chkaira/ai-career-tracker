"""Ready-made starter data, so a fresh install has something to show before the crawler has run.

backend/seed/ holds three small gzipped CSV files made from a real crawl:
  companies.csv.gz  employers: name, website, careers page, ATS, city, visa-sponsor status
  jobs.csv.gz       a snapshot of open listings: title, company, city, link, domain, type, skills (NO descriptions)
  sponsors.csv.gz   the public IND register of recognised sponsors
The crawler replaces the snapshot with fresh, complete data as it visits each careers page, so nothing here goes stale for long."""

import csv
import datetime as dt
import gzip
from pathlib import Path

from sqlalchemy.orm import Session

from app.crawler import sectors
from app.models import Company, Job, JobSkill, Sponsor
from app.repositories import seed as seed_repo

from . import ingest_service as ing

DIR = Path(__file__).resolve().parents[2] / "seed"
CO = ["name", "website", "careers_url", "ats", "ats_slug", "sponsor_status", "sponsor_match", "kvk", "city", "source"]
JB = [
    "company",
    "title",
    "location",
    "city",
    "url",
    "category",
    "domain",
    "job_type",
    "language",
    "remote",
    "posted_at",
    "skills",
]
SP = ["name", "name_norm", "kvk", "snapshot"]


def _write(name: str, cols: list[str], rows) -> int:
    DIR.mkdir(exist_ok=True)
    n = 0
    with gzip.open(DIR / name, "wt", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(cols)
        for r in rows:
            w.writerow(["" if v is None else v for v in r])
            n += 1
    return n


def export(db: Session) -> dict:
    """Write the seed files from the current database (open jobs only, no descriptions, nothing user related)."""
    cos = seed_repo.company_rows(db, CO)
    jobs = seed_repo.open_job_rows(db)
    sps = seed_repo.sponsor_rows(db, SP)
    return {
        "companies": _write("companies.csv.gz", CO, cos),
        "jobs": _write("jobs.csv.gz", JB, jobs),
        "sponsors": _write("sponsors.csv.gz", SP, sps),
    }


def _read(name: str):
    p = DIR / name
    if not p.exists():
        return []
    with gzip.open(p, "rt", newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def available() -> bool:
    return (DIR / "companies.csv.gz").exists()


def load(db: Session, force: bool = False) -> dict:
    """Import the seed data. Does nothing when the database already holds companies (unless force), and never overwrites existing rows."""
    if not force and seed_repo.company_count(db):
        return {"skipped": "database already has data"}
    now = dt.datetime.now(dt.UTC)
    out = {"sponsors": 0, "companies": 0, "jobs": 0}
    if not seed_repo.sponsor_count(db):
        for r in _read("sponsors.csv.gz"):
            db.add(
                Sponsor(name=r["name"], name_norm=r["name_norm"], kvk=r["kvk"] or None, snapshot=r["snapshot"] or None)
            )
            out["sponsors"] += 1
        db.flush()
    have = seed_repo.company_names(db)
    for r in _read("companies.csv.gz"):
        if r["name"] in have:
            continue
        db.add(Company(**{k: (r[k] or None) for k in CO}, next_scan=None))
        out["companies"] += 1  # next_scan empty: the worker visits it soon and replaces the snapshot
    db.flush()
    ids = seed_repo.company_ids(db)
    known = seed_repo.job_urls(db)
    for r in _read("jobs.csv.gz"):
        cid = ids.get(r["company"])
        if not cid or r["url"] in known:
            continue
        # search filters on country, sector and work mode, which the CSV does not carry: work them out the same way the crawler does
        pl = ing.place_of(r["location"] or r["city"], r["url"], "company-site", None, r["title"])
        sec = sectors.classify(r["title"])
        remote = r["remote"] in ("True", "true", "1")
        j = Job(
            company_id=cid,
            title=r["title"],
            location=r["location"] or None,
            city=r["city"] or None,
            url=r["url"],
            category=sectors.category_of(sec),
            sector=sec,
            domain=r["domain"] or None,
            country=pl.country or "NL",
            countries=pl.countries or ["NL"],
            work_mode="remote" if remote and pl.work_mode == "onsite" else pl.work_mode,
            remote_scope=pl.remote_scope,
            dedupe_key=ing.dedupe_key(cid, r["title"]),
            job_type=r["job_type"] or "job",
            language=r["language"] or "english_ok",
            remote=remote,
            posted_at=dt.date.fromisoformat(r["posted_at"]) if r["posted_at"] else None,
            first_seen=now,
            last_seen=now,
            status="open",
        )
        j.skills = [JobSkill(skill=s) for s in dict.fromkeys(filter(None, (r["skills"] or "").split("|")))]
        db.add(j)  # no flush per row: inserts go in batches, which matters when the database is across a network
        known.add(r["url"])
        out["jobs"] += 1
    db.commit()
    return out
