"""Jobs you applied for leave the lists (they live in the Pipeline); saved or skipped ones stay, and so does the company's own page."""

from app.models import Company, Job


def test_applied_jobs_are_hidden_from_the_lists_only_for_that_user(client, make_user, db):
    c = Company(name="Acme")
    db.add(c)
    db.flush()
    jobs = [
        Job(
            company_id=c.id,
            title=f"Python Developer {i}",
            url=f"https://acme.example/{i}",
            source="test",
            sector="tech",
        )
        for i in range(4)
    ]
    db.add_all(jobs)
    db.commit()
    a, b, d, e = [j.id for j in jobs]
    h, _ = make_user()
    for jid, stage in ((a, "applied"), (b, "rejected"), (d, "shortlisted")):
        assert client.put(f"/api/v1/me/jobs/{jid}", json={"stage": stage}, headers=h).status_code == 200

    def ids(headers=None, **q):
        r = client.get("/api/v1/jobs", params=q, headers=headers or {})
        assert r.status_code == 200, r.text
        return {j["id"] for j in r.json()["items"]}, r.json()["total"]

    assert ids(h) == ({d, e}, 2)
    assert ids() == ({a, b, d, e}, 4)
    assert ids(h, company_id=c.id)[0] == {a, b, d, e}
    other, _ = make_user(email="other@example.com")
    assert ids(other)[0] == {a, b, d, e}
