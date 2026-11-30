"""Endpoints no other test reaches, called once each so a broken wiring between the layers shows up."""

from app.models import Task, User
from app.services import ingest_service as ing


def test_follow_and_unfollow_an_employer(client, make_user, db):
    h, _ = make_user()
    c = ing.add_company(db, "Follow Co")
    db.commit()
    sid = client.post(f"/api/v1/me/following/{c.id}", headers=h).json()["search_id"]
    assert (
        client.post(f"/api/v1/me/following/{c.id}", headers=h).json()["search_id"] == sid
    )  # following twice adds nothing
    assert [f["name"] for f in client.get("/api/v1/me/following", headers=h).json()] == ["Follow Co"]
    assert client.delete(f"/api/v1/me/following/{c.id}", headers=h).status_code == 204
    assert client.get("/api/v1/me/following", headers=h).json() == []
    assert client.post("/api/v1/me/following/999999", headers=h).json() == {"detail": "company not found"}


def test_notifications_read_all_and_missing_search(client, make_user):
    h, _ = make_user()
    assert client.post("/api/v1/me/notifications/read-all", headers=h).status_code == 204
    assert client.get("/api/v1/me/notifications?unread=true", headers=h).json() == {"unread": 0, "items": []}
    r = client.get("/api/v1/me/searches/999999/preview", headers=h)
    assert r.status_code == 404 and r.json() == {"detail": "Not Found"}


def test_export_and_sign_out_everywhere(client, make_user):
    h, _ = make_user()
    r = client.get("/api/v1/me/export", headers=h)
    assert (
        r.status_code == 200
        and "attachment" in r.headers["content-disposition"]
        and r.json()["account"]["email"] == "user@example.com"
    )
    r = client.delete("/api/v1/me/sessions", headers=h)
    assert r.status_code == 204 and "refresh_token" in r.headers["set-cookie"]
    assert client.get("/api/v1/me/sessions", headers=h).json() == []


def test_live_search_is_queued_and_csv_downloads(client, make_user, db):
    h, _ = make_user()
    r = client.post("/api/v1/jobs/live-search?q=flutter", headers=h)
    assert r.status_code == 200 and db.get(Task, r.json()["task_id"]).kind == "live_search"
    r = client.get("/api/v1/admin/export/companies.csv", headers=h)
    assert r.status_code == 200 and r.text.startswith("id,name,website")
    assert client.get("/api/v1/admin/export/nothing.csv", headers=h).status_code == 404


def test_mail_pages_for_a_new_account(client, make_user):
    h, _ = make_user()
    assert client.get("/api/v1/mail/accounts", headers=h).json() == []
    assert client.get("/api/v1/mail/events?q=x&status=new", headers=h).json() == {
        "items": [],
        "counts": {"category": {}, "status": {}},
    }
    assert client.get("/api/v1/mail/sync-history", headers=h).json() == []
    assert client.get("/api/v1/mail/sync/999999", headers=h).status_code == 404
    assert client.delete("/api/v1/mail/events", headers=h).status_code == 204
    assert (
        client.get("/api/v1/mail/gmail/callback?error=no", follow_redirects=False)
        .headers["location"]
        .endswith("/inbox?gmail=denied")
    )


def test_cover_letter_import_and_account_deletion(client, make_user, db):
    h, _ = make_user()
    assert client.post("/api/v1/cv/extract-text?filename=letter.txt", content=b"").json() == {"detail": "empty file"}
    assert (
        "Dear"
        in client.post(
            "/api/v1/cv/extract-text?filename=letter.txt", content=b"Dear team, I would like to apply."
        ).json()["text"]
    )
    assert (
        client.post("/api/v1/me/account/delete", headers=h, json={"confirm_email": "other@example.com"}).status_code
        == 400
    )
    assert (
        client.post("/api/v1/me/account/delete", headers=h, json={"confirm_email": "user@example.com"}).status_code
        == 204
    )
    assert db.query(User).count() == 0
