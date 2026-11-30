"""Real answers must match the documented shapes in app/schemas/responses*.py, with no field missing from the documentation.
`contracts.py` checks this for every request any test makes; here every operation must have such a shape, and the main ones are exercised."""

import datetime as dt

import contracts
from pydantic import TypeAdapter

from app.models import Job, MailAccount, MailEvent, Notification, User
from app.schemas import responses as r
from app.services import ingest_service as ing


def _check(model, response):
    assert response.status_code < 300, response.text
    TypeAdapter(model).validate_python(response.json())
    return response.json()


def test_documented_shapes_match_real_answers(client, make_user, db):
    h, me = make_user("admin@example.com")
    uid = db.query(User).one().id
    c = ing.add_company(db, "Shape Co", "https://shape.nl")
    db.flush()
    ing.store_jobs(
        db,
        c,
        [
            dict(
                title="Python Developer",
                location="Eindhoven, Netherlands",
                url="https://shape.nl/py",
                description="python " * 40,
                posted_at=dt.date.today(),
            )
        ],
    )
    db.commit()
    jid = db.query(Job).one().id
    db.add(Notification(user_id=uid, title="Hello", body=None, data={"job_ids": [jid]}))
    account = MailAccount(
        user_id=uid,
        provider="gmail",
        label="Gmail",
        host="gmail.googleapis.com",
        port=443,
        username="me@example.com",
        folder="INBOX",
        days_back=60,
        secret_enc="x",
    )
    db.add(account)
    db.flush()
    db.add(
        MailEvent(
            user_id=uid,
            account_id=account.id,
            job_id=jid,
            message_id="m1",
            category="interview_invite",
            subject="Interview",
            status="new",
            confidence=0.9,
            classifier="rules",
        )
    )
    db.commit()

    assert _check(r.CompanyPage, client.get("/api/v1/companies"))["items"]
    _check(r.CompanyOut, client.get(f"/api/v1/companies/{c.id}"))
    client.put(f"/api/v1/me/jobs/{jid}", headers=h, json={"stage": "applied", "notes": "sent"})
    assert _check(r.PipelineOut, client.get("/api/v1/me/pipeline", headers=h))["items"][0]["emails"]
    _check(
        r.SavedSearchOut,
        client.post(
            "/api/v1/me/searches", headers=h, json={"name": "x", "params": {"q": "python"}, "alert_frequency": "off"}
        ),
    )
    assert _check(list[r.SavedSearchOut], client.get("/api/v1/me/searches", headers=h))
    assert _check(r.NotificationsOut, client.get("/api/v1/me/notifications", headers=h))["items"]
    client.post(f"/api/v1/me/following/{c.id}", headers=h)
    assert _check(list[r.FollowedCompany], client.get("/api/v1/me/following", headers=h))
    _check(r.JobTaskOut, client.post(f"/api/v1/me/jobs/{jid}/tasks", headers=h, json={"title": "Call back"}))
    assert _check(list[r.JobTaskOut], client.get(f"/api/v1/me/jobs/{jid}/tasks", headers=h))
    assert _check(list[r.DeviceSession], client.get("/api/v1/me/sessions", headers=h))
    assert _check(list[r.MailAccountOut], client.get("/api/v1/mail/accounts", headers=h))
    client.post("/api/v1/admin/tasks", headers=h, json={"kind": "logos"})
    assert _check(list[r.CrawlTaskOut], client.get("/api/v1/admin/tasks", headers=h))
    assert _check(list[r.AdminUserOut], client.get("/api/v1/admin/users", headers=h))
    assert _check(r.VersionOut, client.get("/api/v1/version"))["changelog"]


def test_every_operation_documents_its_success_answer():
    undocumented = [
        f"{method} {c.path}" for c in contracts.operations() for method in c.methods if not contracts.documented(c)
    ]
    assert not undocumented, undocumented
