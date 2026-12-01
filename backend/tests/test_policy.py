"""Storage policy (domains, max age), retention purge, clearing data, and the domain filter."""

import datetime as dt

import pytest
from sqlalchemy import select, text

from app.core.config import settings
from app.crawler import sectors
from app.crawler.domains import classify, parse
from app.models import Job, UserJob
from app.services import ingest_service as ing
from app.services import maintenance_service as maint


def J(title, desc="", days_ago=None, n=[0]):
    n[0] += 1
    posted = (dt.date.today() - dt.timedelta(days=days_ago)).isoformat() if days_ago is not None else None
    return dict(
        title=title, location="Amsterdam, Netherlands", url=f"https://x.nl/{n[0]}", description=desc, posted_at=posted
    )


def test_classify_titles_and_descriptions():
    assert classify("Senior iOS Developer") == "mobile"
    assert classify("Flutter Engineer") == "mobile"
    assert classify("Backend Engineer (Python)") == "backend"
    assert classify("Full-Stack Developer") == "fullstack"
    assert classify("Data Engineer") == "data"
    assert classify("Software Engineer") == "software"  # generic title, no stack hint
    assert classify("Software Engineer", "spring microservices postgres rest api") == "backend"
    assert classify("Account Manager") == "other"
    assert parse("Mobile, backend, nonsense") == {"mobile", "backend"} and parse("") == set()


def test_only_configured_domains_are_stored(db, monkeypatch):
    c = ing.add_company(db, "Acme")
    monkeypatch.setattr(settings, "keep_domains", "mobile")
    monkeypatch.setattr(settings, "fields_mode", "manual")
    n = ing.store_jobs(db, c, [J("Flutter Developer"), J("Backend Engineer"), J("Data Engineer"), J("iOS Developer")])
    db.commit()
    assert n == 2
    assert {j.domain for j in db.scalars(select(Job))} == {"mobile"}


def test_everything_stored_when_no_domain_filter(db, monkeypatch):
    c = ing.add_company(db, "Acme")
    monkeypatch.setattr(settings, "keep_domains", "")
    assert ing.store_jobs(db, c, [J("Flutter Developer"), J("Backend Engineer")]) == 2


def test_old_job_board_postings_are_skipped(db, monkeypatch):
    c = ing.add_company(db, "Acme")
    monkeypatch.setattr(settings, "max_job_age_days", 30)
    jobs = [J("Backend Engineer", days_ago=5), J("Backend Developer", days_ago=90), J("Python Developer")]
    n = ing.store_jobs(db, c, jobs, source="board:indeed", expire=False)
    db.commit()  # no date -> kept
    assert n == 2


def test_age_limit_spares_what_the_employer_still_lists(db, monkeypatch):
    c = ing.add_company(db, "Acme")
    monkeypatch.setattr(settings, "max_job_age_days", 30)
    assert ing.store_jobs(db, c, [J("Backend Engineer", days_ago=900), J("Python Developer", days_ago=900)]) == 2
    ing.store_jobs(db, c, [J("Java Developer", days_ago=5)], source="board:indeed", expire=False)
    db.commit()
    listed, gone, board = db.scalars(select(Job).order_by(Job.id)).all()
    long_ago = dt.datetime.now(dt.UTC) - dt.timedelta(days=100)
    gone.last_seen = long_ago  # the employer's site has not shown it for longer than the limit
    board.posted_at = long_ago.date()
    db.commit()
    assert maint.purge_old(db)["too_old_deleted"] == 2
    assert [j.id for j in db.scalars(select(Job))] == [listed.id]


def test_purge_deletes_old_and_long_expired_but_never_saved(db, make_user, monkeypatch):
    c = ing.add_company(db, "Acme")
    ing.store_jobs(
        db,
        c,
        [J("Backend Engineer A", days_ago=2), J("Backend Engineer B", days_ago=2), J("Backend Engineer C", days_ago=2)],
    )
    db.commit()
    a, b, cc = db.scalars(select(Job).order_by(Job.id)).all()
    old = dt.datetime.now(dt.UTC) - dt.timedelta(days=100)
    a.status, a.last_seen = "expired", old  # expired long ago -> deleted
    b.status, b.last_seen = "expired", old  # expired long ago but saved -> kept
    from app.models import User

    u = User(email="s@example.com", password_hash="x", name="s", is_active=True)
    db.add(u)
    db.flush()
    db.add(UserJob(user_id=u.id, job_id=b.id))
    db.commit()
    monkeypatch.setattr(settings, "delete_expired_after_days", 60)
    r = maint.purge_old(db)
    assert r["expired_deleted"] == 1
    assert {j.id for j in db.scalars(select(Job))} == {b.id, cc.id}


@pytest.mark.parametrize(
    "title,domain",
    [
        ("Softwareentwickler (m/w/d)", "software"),
        ("Software Entwickler", "software"),
        ("Praktikum in der Softwareentwicklung (m/w/d)", "software"),
        ("Fachinformatiker Anwendungsentwicklung", "software"),
        ("Webentwickler", "frontend"),
        ("App-Entwickler", "mobile"),
        ("Systemadministrator (m/w/d)", "devops"),
        ("Datenanalyst", "data"),
        ("Softwaretester", "qa"),
        ("Sviluppatore Software", "software"),
        ("Programmatore PLC", "embedded"),
        ("Sviluppatrice Web", "frontend"),
        ("Sistemista Linux", "devops"),
        ("Analista Programmatore", "software"),
        # other kinds of "developer" stay out
        ("Produktentwickler Lebensmittel", "other"),
        ("Personalentwickler", "other"),
        ("Sviluppatore Commerciale", "other"),
        ("Datenschutzbeauftragter", "other"),
    ],
)
def test_german_and_italian_developer_titles(title, domain):
    assert classify(title) == domain
    if domain != "other":
        assert sectors.classify(title) == "tech"  # or the storage policy drops it before looking at the domain


def test_prune_applies_current_policy_to_stored_jobs(db, monkeypatch):
    c = ing.add_company(db, "Acme")
    monkeypatch.setattr(settings, "keep_domains", "")
    ing.store_jobs(db, c, [J("Flutter Developer"), J("Backend Engineer"), J("Data Engineer")])
    db.commit()
    monkeypatch.setattr(settings, "keep_domains", "mobile,backend")
    monkeypatch.setattr(settings, "fields_mode", "manual")
    assert maint.prune_to_policy(db)["other_domains_deleted"] == 1
    assert sorted(j.domain for j in db.scalars(select(Job))) == ["backend", "mobile"]


def test_clear_jobs_and_all(db):
    c = ing.add_company(db, "Acme")
    ing.store_jobs(db, c, [J("Backend Engineer")])
    db.commit()
    assert maint.clear_jobs(db) == {"jobs_deleted": 1}
    assert db.scalar(text("select count(*) from companies")) == 1
    assert maint.clear_all(db)["companies_deleted"] == 1


def test_maintenance_endpoints_are_admin_only_and_need_confirmation(client, make_user):
    h, _ = make_user()
    assert client.post("/api/v1/admin/maintenance/purge", headers=h).status_code == 403  # operator but not admin
    ha, _ = make_user("admin@example.com")
    assert client.post("/api/v1/admin/maintenance/purge", headers=ha).status_code == 200
    assert client.post("/api/v1/admin/maintenance/clear_jobs", headers=ha).status_code == 400  # needs confirm
    assert client.post("/api/v1/admin/maintenance/clear_jobs", json={"confirm": True}, headers=ha).status_code == 200
    assert client.post("/api/v1/admin/maintenance/nope", headers=ha).status_code == 404


def test_search_filters_by_domain_and_returns_facet(db, client, monkeypatch):
    c = ing.add_company(db, "Acme")
    monkeypatch.setattr(settings, "keep_domains", "")
    ing.store_jobs(db, c, [J("Flutter Developer"), J("Backend Engineer")])
    db.commit()
    r = client.get("/api/v1/jobs", params={"domain": "mobile"}).json()
    assert [j["title"] for j in r["items"]] == ["Flutter Developer"] and r["items"][0]["domain"] == "mobile"
    assert {f["value"] for f in r["facets"]["domain"]} == {"mobile"} or "mobile" in {
        f["value"] for f in r["facets"]["domain"]
    }


def test_how_recent_counts_and_board_window(client, make_user, db, monkeypatch):
    h = make_user("admin@example.com")[0]
    c = ing.add_company(db, "Acme")
    ing.store_jobs(
        db,
        c,
        source="board:indeed",
        expire=False,
        jobs=[
            J("Backend Engineer", days_ago=2),
            J("Data Engineer", days_ago=45),
            J("Platform Engineer", days_ago=200),
            J("Go Developer"),
        ],
    )
    db.commit()
    a = client.get("/api/v1/admin/policy", headers=h).json()["by_age"]
    assert (a["older_10"], a["older_30"], a["older_90"], a["older_180"], a["undated"], a["open"]) == (2, 2, 1, 1, 1, 4)
    p = client.get("/api/v1/admin/policy", headers=h).json()
    body = {k: p[k] for k in ("countries", "keep_remote", "keep_domains", "delete_expired_after_days")}
    assert client.put("/api/v1/admin/policy", headers=h, json={**body, "max_job_age_days": 30}).status_code == 200
    from app.crawler import boards
    from app.services import boards_service

    seen = {}
    monkeypatch.setattr(
        boards,
        "search_site",
        lambda site, term, country, results=30, hours_old=168, **k: (seen.setdefault("hours", hours_old), ([], None))[
            1
        ],
    )
    boards_service.run(
        db,
        {
            "searches": [
                {
                    "term": "python",
                    "country": "NL",
                    "boards": [{"site": "indeed", "skip": None, "where": "Netherlands"}],
                }
            ]
        },
    )
    assert seen["hours"] == 30 * 24  # boards are asked for the same window
    r = client.post("/api/v1/admin/maintenance/purge", headers=h, json={}).json()
    assert r["too_old_deleted"] == 2  # 45 and 200 days old
