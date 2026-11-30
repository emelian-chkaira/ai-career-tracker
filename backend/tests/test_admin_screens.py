"""The Crawler page's endpoints, each called against a little data."""

from app.models import Company, Job
from app.services import ingest_service as ing


def test_operator_reads_filters_and_changes_the_catalogue(client, make_user, db):
    h, _ = make_user("admin@example.com")
    c = ing.add_company(db, "Catalogue Co", "https://cat.nl")
    db.flush()
    ing.store_jobs(
        db,
        c,
        [
            dict(
                title="Flutter Developer",
                location="Eindhoven, Netherlands",
                url="https://cat.nl/f",
                description="flutter",
                posted_at=None,
            )
        ],
    )
    db.commit()
    for path in ("stats", "pipeline", "worker", "policy", "boards", "source-health", "filters", "schedule", "perf"):
        r = client.get(f"/api/v1/admin/{path}", headers=h)
        assert r.status_code == 200, f"{path}: {r.text}"
    companies = client.get("/api/v1/admin/companies?q=cata&status=has_jobs&sort=jobs&source=site", headers=h).json()
    assert companies["total"] == 1 and companies["items"][0]["open_jobs"] == 1
    assert client.get("/api/v1/admin/companies?status=nope", headers=h).status_code == 400
    assert client.get("/api/v1/admin/jobs?q=flutter&sort=title&older_than_days=1000", headers=h).json()["total"] == 0
    assert client.get("/api/v1/admin/jobs?q=flutter", headers=h).json()["total"] == 1
    assert client.patch(
        f"/api/v1/admin/companies/{c.id}", headers=h, json={"notes": "good", "website": "cat.example"}
    ).json() == {"ok": True}
    assert client.post(
        "/api/v1/admin/jobs/bulk",
        headers=h,
        json={"action": "expire", "all_matching": True, "confirm": True, "q": "flutter"},
    ).json() == {"changed": 1}
    db.expire_all()
    assert db.query(Job).one().status == "expired" and db.get(Company, c.id).website == "https://cat.example"
    assert (
        client.post(
            "/api/v1/admin/companies/bulk", headers=h, json={"text": "Catalogue Co\nexample.org", "scan": False}
        ).json()["added"]
        == 1
    )
    assert client.delete("/api/v1/admin/tasks", headers=h).json() == {"removed": 0}
