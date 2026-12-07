"""The queries only the worker, the command line and housekeeping use: the API tests never reach them."""

import datetime as dt
import uuid

from app.models import Job, JobTask, Sponsor, Task, User
from app.repositories import crawl, crawl_stats, kv, maintenance, queue, search, seed, sponsors, tracking
from app.services import ingest_service as ing


def NOW():
    return dt.datetime.now(dt.UTC)


def _job(title, url, **extra):
    return dict(title=title, location="Eindhoven, Netherlands", url=url, description="python " * 40, **extra)


def _two_employers(db):
    a = ing.add_company(db, "Alpha Works", "https://alpha.nl")
    b = ing.add_company(db, "Beta Labs", "https://beta.nl")
    a.ats, a.ats_slug = "greenhouse", "alpha"
    db.flush()
    ing.store_jobs(
        db,
        a,
        [
            _job("Python Developer", "https://alpha.nl/py", posted_at=dt.date.today() - dt.timedelta(days=9)),
            _job(
                "Backend Intern",
                "https://alpha.nl/intern",
                posted_at=dt.date.today() - dt.timedelta(days=2),
                kind="internship",
            ),
        ],
    )
    db.commit()
    return a, b


def test_which_employers_to_read(db):
    a, b = _two_employers(db)
    assert set(crawl.readable_ids(db)) == {a.id, b.id}
    b.last_scan, b.next_scan = NOW(), NOW() + dt.timedelta(days=1)
    db.commit()
    assert crawl.readable_ids(db, unscanned=True) == [a.id]
    assert crawl.readable_ids(db, due_before=NOW()) == [a.id]
    assert crawl.ids_with_job_system(db, [a.id, b.id]) == {a.id}
    assert set(crawl.ids_missing_logo_or_text(db)) == {a.id, b.id}
    assert crawl.ids_least_recently_read(db) == [a.id, b.id]
    assert dict(list(crawl.last_scans(db)))[a.id] is None
    assert crawl.ids_for_student_pages(db) == [a.id, b.id]  # the one with open jobs first
    assert crawl.due_ids(db, NOW(), [], 1, 5) == [a.id]
    assert crawl.due_ids(db, NOW(), [a.id], 1, 5) == []
    assert crawl.claim(db, [a.id, b.id], 15) == {a.id}  # b is not due yet
    assert crawl.claim(db, [a.id], 15) == set()  # already claimed
    db.commit()


def test_an_employer_without_a_website_is_tried_once(db):
    a, _b = _two_employers(db)
    c = ing.add_company(db, "Nowebsite")  # never visited and no website yet: the scan looks the website up
    db.commit()
    assert c.website is None and c.id in crawl.readable_ids(db, unscanned=True)
    assert c.id not in crawl.readable_ids(db) and crawl.due_ids(db, NOW(), [], 5, 5)[0] == c.id
    c.last_scan = NOW()  # tried: from now on it needs a website to be read again
    db.commit()
    assert c.id not in crawl.readable_ids(db, unscanned=True)
    assert c.id not in crawl.due_ids(db, NOW(), [], 5, 5)


def test_finding_and_counting(db):
    a, b = _two_employers(db)
    assert {c.id for c in crawl.all_companies(db)} == {a.id, b.id}
    assert crawl.company_exists(db, "Beta Labs") and not crawl.company_exists(db, "Gamma")
    assert crawl.company_ids_named_like(db, "alph") == [a.id]
    assert crawl.known_job_systems(db) == {("greenhouse", "alpha")}
    assert crawl.company_names_lower(db) == {"alpha works", "beta labs"}
    assert crawl.job_urls(db, a.id) == {"https://alpha.nl/py", "https://alpha.nl/intern"}
    assert crawl.count_tech(db, a.id) == 2 and crawl.count_student_jobs(db, a.id) == 1


def test_housekeeping_lookups(db):
    _two_employers(db)
    ids = [i for (i,) in db.query(Job.id).order_by(Job.id)]
    maintenance.set_domain(db, ids[0], "data")
    db.commit()
    assert db.get(Job, ids[0], populate_existing=True).domain == "data"
    assert search.ordered_ids(db, ids, "oldest") == ids
    assert search.ordered_ids(db, ids, "newest") == ids[::-1]
    summary = crawl_stats.job_summary(db)
    assert (summary["companies"], summary["jobs_open"], summary["jobs_expired"]) == (2, 2, 0)
    assert sum(summary["by_domain"].values()) == 2


def test_seed_export_rows(db):
    a, b = _two_employers(db)
    assert [r[0] for r in seed.company_rows(db, ["name", "website"])] == ["Alpha Works", "Beta Labs"]
    assert {r[1] for r in seed.open_job_rows(db)} == {"Python Developer", "Backend Intern"}
    db.add(Sponsor(name="Zeta B.V.", name_norm="zeta", kvk="123"))
    db.commit()
    try:
        assert [r[0] for r in seed.sponsor_rows(db, ["name"])] == ["Zeta B.V."]
        assert sponsors.by_kvk(db, "123").name == "Zeta B.V."
        assert sponsors.by_name(db, "zeta").name == "Zeta B.V."
        assert sponsors.by_name_prefix(db, "zeta") is None  # needs a word after the brand
        assert [s.name for s in sponsors.name_contains(db, "et")] == ["Zeta B.V."]
    finally:
        sponsors.clear(db)  # not truncated between tests
        db.commit()
    assert sponsors.empty(db)


def test_heartbeats_and_interrupted_tasks(db):
    from app.models import KV

    db.add_all([KV(k="test-beat:old", v='{"at": 10}'), KV(k="test-beat:new", v='{"at": 1000}')])
    sync, scan = Task(kind="mail_sync", status="running"), Task(kind="scan_all", status="running")
    db.add_all([sync, scan])
    db.commit()
    kv.prune_heartbeats(db, "test-beat:", "test-old-beat", 500)
    queue.fail_interrupted_by_restart(db)
    db.commit()
    assert db.get(KV, "test-beat:old", populate_existing=True) is None
    assert db.get(KV, "test-beat:new") is not None
    assert db.get(Task, sync.id, populate_existing=True).status == "failed"
    assert (
        db.get(Task, scan.id, populate_existing=True).status == "running"
    )  # the worker's task is not the API's to fail
    kv.delete_key(db, "test-beat:new")
    db.commit()


def test_open_task_count(db, make_user):
    make_user()
    _two_employers(db)
    uid, jid = db.query(User).one().id, db.query(Job).first().id
    db.add_all(
        [JobTask(user_id=uid, job_id=jid, title="Call"), JobTask(user_id=uid, job_id=jid, title="Done", done_at=NOW())]
    )
    db.commit()
    assert tracking.open_task_count(db, uid) == 1
    assert tracking.open_task_count(db, uuid.uuid4()) == 0
