"""E-mails on the pipeline board, and reading one live from Gmail (faked: no network). The text is never stored."""

import datetime as dt

from sqlalchemy import select

from app.core.secretbox import seal
from app.models import Company, Job, MailAccount, MailEvent, User, UserJob
from app.services import gmail_service as gm
from app.services import mail_service as ms


def seed(db, email="user@example.com"):
    u = db.scalar(select(User).where(User.email == email))
    c = Company(name="Acme")
    db.add(c)
    db.flush()
    j = Job(company_id=c.id, title="Backend Developer", url="https://acme.example/1", source="test")
    db.add(j)
    db.flush()
    db.add(UserJob(user_id=u.id, job_id=j.id, stage="applied"))

    def ev(mid, day, status="new"):
        e = MailEvent(
            user_id=u.id,
            message_id=mid,
            subject=f"Subject {mid}",
            category="application_received",
            job_id=j.id,
            status=status,
            received_at=dt.datetime(2026, 11, day, tzinfo=dt.UTC),
        )
        db.add(e)
        db.flush()
        return e.id

    ids = [ev("<old@acme>", 1), ev("<new@acme>", 5), ev("<gone@acme>", 9, "dismissed")]
    db.commit()
    return u, ids


def test_pipeline_lists_linked_emails_newest_first_without_dismissed(client, make_user, db):
    h, _ = make_user()
    seed(db)
    [item] = client.get("/api/v1/me/pipeline", headers=h).json()["items"]
    assert [m["subject"] for m in item["emails"]] == ["Subject <new@acme>", "Subject <old@acme>"]
    assert item["emails"][0]["link"] == "https://mail.google.com/mail/u/0/#search/rfc822msgid%3Anew%40acme"


def test_message_is_read_live_only_by_its_owner(client, make_user, db, monkeypatch):
    h, _ = make_user()
    u, ids = seed(db)
    url = f"/api/v1/mail/events/{ids[0]}/message"
    assert client.get(url, headers=h).status_code == 409  # no mailbox connected
    db.add(
        MailAccount(
            user_id=u.id, provider="gmail", label="g", host="h", username="u@example.com", secret_enc=seal("refresh")
        )
    )
    db.commit()
    seen = []
    monkeypatch.setattr(
        gm,
        "read",
        lambda token, mid: (
            seen.append((token, mid)) or {"subject": "Hi", "sender": "Acme", "date": None, "body": "Dear you"}
        ),
    )
    r = client.get(url, headers=h)
    assert (
        r.status_code == 200
        and r.json()["body"] == "Dear you"
        and r.headers["cache-control"] == "no-store"
        and seen == [("refresh", "<old@acme>")]
    )
    other, _ = make_user(email="other@example.com")
    assert client.get(url, headers=other).status_code == 404 and client.get(url).status_code == 401
    monkeypatch.setattr(gm, "read", lambda *a: None)
    assert client.get(url, headers=h).status_code == 404

    def boom(*a):
        raise ms.MailError("Reconnect Gmail")

    monkeypatch.setattr(gm, "read", boom)
    r = client.get(url, headers=h)
    assert r.status_code == 502 and "Reconnect" in r.text


def test_gmail_read_searches_by_message_id_and_refuses_extra_search_words(monkeypatch):
    calls = []

    def fake_get(path, token, **params):
        calls.append((path, params))
        if path == "/messages":
            return {"messages": [{"id": "abc123"}]}
        return {
            "id": "abc123",
            "payload": {
                "mimeType": "text/plain",
                "headers": [{"name": "Subject", "value": "Hello"}],
                "body": {"data": "RGVhciB5b3U="},
            },
        }

    monkeypatch.setattr(gm, "access_token", lambda t: "tok")
    monkeypatch.setattr(gm, "_get", fake_get)
    assert gm.read("r", "<x@y>")["body"] == "Dear you"
    assert calls[0] == ("/messages", {"q": "rfc822msgid:x@y", "maxResults": 1}) and calls[1][0] == "/messages/abc123"
    calls.clear()
    assert gm.read("r", "<x@y> OR from:bank") is None and gm.read("r", "gmail-../x") is None and not calls
    assert gm.read("r", "gmail-abc123")["subject"] == "Hello" and calls == [("/messages/abc123", {"format": "full"})]
