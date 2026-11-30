"""Database housekeeping: retention purge, applying the storage policy to existing rows, domain backfill, and clearing data.

Every action has a PREVIEW (how many rows it would touch) and returns counts. Jobs that someone saved to a pipeline (user_jobs) are never removed by purge/prune."""

from sqlalchemy.orm import Session

from app.crawler import domains
from app.models import Company
from app.repositories import (
    crawl as crawl_repo,
)
from app.repositories import (
    jobs as jobs_repo,
)
from app.repositories import (
    maintenance as repo,
)
from app.repositories import (
    pipeline as pipeline_repo,
)
from app.repositories import (
    saved_searches as searches_repo,
)

from . import policy_service


def _purge_rules(p: dict) -> dict[str, tuple[str, dict]]:
    out = {}
    if p["delete_expired_after_days"]:
        out["expired_deleted"] = repo.expired_longer_than(p["delete_expired_after_days"])
    if p["max_job_age_days"]:
        out["too_old_deleted"] = repo.older_than(p["max_job_age_days"])
    return out


def _prune_rule(p: dict) -> tuple[str, dict] | None:
    """Jobs outside the fields collected; None when everything is collected."""
    if not p["keep_domains"] and not p["keep_sectors"]:
        return None
    return repo.outside_fields(list(p["keep_domains"]), list(p["keep_sectors"]))


def backfill_domains(db: Session, only_missing: bool = True) -> int:
    """Classify jobs that have no domain yet (or all of them) with the current rules."""
    done = 0
    for jid, title, desc, sk in repo.rows_to_classify(db, only_missing):
        repo.set_domain(db, jid, domains.classify(title, desc or "", sk.split(",") if sk else []))
        done += 1
    db.commit()
    return done


def purge_old(db: Session) -> dict:
    """Retention: delete long-expired jobs and jobs older than the age limit (never saved/pipeline jobs)."""
    out = {"expired_deleted": 0, "too_old_deleted": 0}
    for k, rule in _purge_rules(policy_service.current()).items():
        out[k] = repo.delete_jobs(db, rule)
    db.commit()
    return out


def prune_to_policy(db: Session) -> dict:
    """Apply the CURRENT storage policy to jobs already stored: drop domains you no longer keep, plus everything purge_old removes."""
    backfill_domains(db)
    out = {"other_domains_deleted": 0}
    rule = _prune_rule(policy_service.current())
    if rule:
        out["other_domains_deleted"] = repo.delete_jobs(db, rule)
    db.commit()
    out.update(purge_old(db))
    return out


def clear_jobs(db: Session) -> dict:
    """Delete ALL jobs (also removes users' pipeline entries for them). Companies, users and settings stay."""
    n = repo.delete_jobs(db, repo.EVERY_JOB)
    db.commit()
    return {"jobs_deleted": n}


def clear_all(db: Session) -> dict:
    """Delete all jobs AND all companies. Users, accounts, saved searches and alerts stay."""
    j = repo.delete_jobs(db, repo.EVERY_JOB)
    c = repo.delete_all_companies(db)
    db.commit()
    return {"jobs_deleted": j, "companies_deleted": c}


def preview(db: Session, action: str) -> dict:
    """What the action WOULD do right now, without changing anything."""
    p = policy_service.current()
    if action == "backfill_domains":
        return {"jobs_to_classify": repo.count_jobs(db, repo.NO_DOMAIN)}
    if action == "purge":
        return {
            k.replace("_deleted", "_to_delete"): repo.count_jobs(db, rule) for k, rule in _purge_rules(p).items()
        } or {"nothing_to_do": 0}
    if action == "prune":
        out = {}
        rule = _prune_rule(p)
        if rule:
            out["other_domains_to_delete"] = repo.count_jobs(db, rule)
        out.update({k.replace("_deleted", "_to_delete"): repo.count_jobs(db, r) for k, r in _purge_rules(p).items()})
        return out or {"nothing_to_do": 0}
    if action == "clear_jobs":
        return {
            "jobs_to_delete": repo.count_jobs(db, repo.EVERY_JOB),
            "pipeline_entries_lost": pipeline_repo.count_all(db),
        }
    if action == "clear_all":
        return {
            "jobs_to_delete": repo.count_jobs(db, repo.EVERY_JOB),
            "companies_to_delete": repo.count_companies(db),
            "pipeline_entries_lost": pipeline_repo.count_all(db),
        }
    raise KeyError(action)


ACTIONS = {
    "backfill_domains": lambda db: {"classified": backfill_domains(db)},
    "purge": purge_old,
    "prune": prune_to_policy,
    "clear_jobs": clear_jobs,
    "clear_all": clear_all,
}
DESTRUCTIVE = {"clear_jobs", "clear_all"}


def merge_companies(db, keep_id: int, drop_ids: list[int]) -> dict:
    """Fold duplicate employers into one: their jobs (minus postings the kept one already has), inbox links and follows move over,
    empty fields are filled from the duplicates, then the duplicates are deleted. Jobs someone tracks are always kept."""
    from . import ingest_service as ing

    keep = db.get(Company, keep_id)
    moved = dropped = 0
    have = crawl_repo.open_role_keys(db, keep_id)
    tracked = pipeline_repo.tracked_job_ids(db)
    for did in drop_ids:
        d = db.get(Company, did)
        if not d or did == keep_id:
            continue
        for k in ("website", "careers_url", "ats", "ats_slug", "city", "address", "logo", "description", "kvk"):
            if not getattr(keep, k) and getattr(d, k):
                setattr(keep, k, getattr(d, k))
        for j in crawl_repo.jobs_of(db, did):
            key = ing.dedupe_key(keep_id, j.title, j.location)
            if key in have and j.status == "open" and j.id not in tracked:
                db.delete(j)
                dropped += 1
                continue
            j.company_id, j.dedupe_key = keep_id, key
            have.add(key)
            moved += 1
        repo.move_mail_events(db, did, keep_id)
        for s in searches_repo.everyones(db):
            p = dict(s.params or {})
            if str(p.get("follow_company")) == str(did) or p.get("company_id") == did:
                if "follow_company" in p:
                    p["follow_company"] = keep_id
                if p.get("company_id") == did:
                    p["company_id"] = keep_id
                s.params = p
        db.flush()
        db.delete(d)
    db.commit()
    return {"kept": keep.name, "jobs_moved": moved, "duplicate_jobs_removed": dropped}


def collapse_duplicates(db, progress=None) -> dict:
    """One role, one job, for what is already stored (new postings are folded on arrival, see ingest_service.fold).
    1. Titles that are link labels ('Skip to main content') get the title from their link, or are removed.
    2. Every job gets the new role key; open jobs with the same key at the same employer are folded into one:
       a job someone tracks wins, then the employer's own page over a job board, then the oldest. Tracked duplicates are never deleted."""
    from app.crawler import dedupe, places, sectors

    from . import ingest_service as ing

    tracked = pipeline_repo.tracked_job_ids(db)
    fixed = removed = 0
    for j in repo.open_jobs(db):
        if not dedupe.nav_label(j.title):
            continue
        t = dedupe.title_from_url(j.url)
        if t:
            j.title = t
            j.sector = sectors.classify(t)
            j.category = sectors.category_of(j.sector)
            fixed += 1
        elif j.id not in tracked:
            db.delete(j)
            removed += 1
    db.flush()
    split = _split_wrong_groups(db)
    rows = repo.role_key_rows(db)
    keys = [dict(id=i, k=dedupe.role_key(c, t)) for i, c, t in rows]
    for k in range(0, len(keys), 2000):
        repo.set_role_keys(db, keys[k : k + 2000])
    db.commit()
    groups = repo.duplicate_groups(db)
    merged = 0
    for n, (_cid, _key, ids) in enumerate(groups):
        jobs = list(jobs_repo.by_ids(db, ids))
        jobs.sort(
            key=lambda x: (x.id not in tracked, ing.BOARD(x.source), not x.city, x.first_seen or x.last_seen, x.id)
        )
        keep, rest = jobs[0], jobs[1:]
        for d in rest:
            if d.id in tracked:
                continue  # someone follows this one: leave it alone
            pl = places.Place(list(d.countries or []), d.work_mode or "onsite", d.remote_scope)
            ing.fold(keep, d.url, d.location or "", pl, d.source or "company-site", d.description or "")
            for a in d.alternates or []:
                if a["url"] != keep.url and all(a["url"] != b["url"] for b in keep.alternates or []):
                    keep.alternates = [*(keep.alternates or []), a]
            db.delete(d)
            merged += 1
        if n % 50 == 0:
            db.commit()
            if progress:
                progress(groups=len(groups), done=n, merged=merged)
    for j in repo.open_with_alternates(db, 0):  # tidy locations kept from before
        alts = [{**a, "location": dedupe.sane_location(a.get("location"))} for a in j.alternates]
        alts = [{**a, "city": a.get("city") or ing.city_of(a["location"])} for a in alts]
        if alts != j.alternates:
            j.alternates = alts
    db.commit()
    return {
        "titles_fixed": fixed,
        "link_labels_removed": removed,
        "wrong_groups_split": split,
        "duplicate_groups": len(groups),
        "jobs_merged": merged,
    }


def _split_wrong_groups(db) -> int:
    """Undo groups that were formed by a junk title: when most of a job's other links name a different job in their address
    ('/jobs/factory-manager/' under 'Petroleum Engineer'), those links become jobs of their own again."""
    from app.crawler import dedupe

    from . import ingest_service as ing

    n = 0
    for j in list(repo.open_with_alternates(db, 1)):
        named = [(a, dedupe.title_from_url(a["url"])) for a in j.alternates]
        other = [(a, t) for a, t in named if t and not dedupe.similar(t, j.title)]
        if len(other) * 2 < len(j.alternates):
            continue  # most links agree with the title: a real multi-location role
        keep = [a for a in j.alternates if all(a["url"] != o["url"] for o, _ in other)]
        j.alternates = keep
        db.flush()
        co = db.get(Company, j.company_id)
        for a, t in other:
            n += ing.store_jobs(
                db,
                co,
                [dict(title=t, location=a.get("location") or "", url=a["url"], description="")],
                source=a.get("source") or "company-site",
                expire=False,
            )
    db.commit()
    return n
