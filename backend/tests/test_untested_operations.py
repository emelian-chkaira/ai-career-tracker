"""Operations no other test calls. Their answers are checked against the documented shapes by `contracts.py`."""

import base64
import datetime as dt

from app.core.config import settings
from app.cvtools import cv as cvmod
from app.cvtools import latexcv
from app.models import Job, MailAccount, User
from app.services import gmail_service as gm
from app.services import ingest_service as ing
from app.services import llm_service as llm

CV = {
    "name": "Ada",
    "email": "ada@example.com",
    "skills": ["Python"],
    "summary": "Developer",
    "experience": [{"heading": "Dev | Acme", "bullets": ["Built APIs in Python"]}],
}


def _job(db) -> int:
    c = ing.add_company(db, "Gap Co", "https://gap.nl")
    db.flush()
    ing.store_jobs(
        db,
        c,
        [
            dict(
                title="Python Developer",
                location="Eindhoven, Netherlands",
                url="https://gap.nl/py",
                description="python " * 40,
                posted_at=dt.date.today(),
            )
        ],
    )
    db.commit()
    return db.query(Job).one().id


def _compiled(monkeypatch):
    monkeypatch.setattr(
        latexcv,
        "compile_any",
        lambda src, mode="auto": {"pdf": b"%PDF-1.4", "error": "", "engine": "local:test", "local_available": True},
    )


def test_readiness_and_task_progress(client, db):
    assert client.get("/readyz").json() == {"ok": True}
    tid = client.post("/api/v1/jobs/live-search", params={"q": "python"}).json()["task_id"]
    assert client.get(f"/api/v1/tasks/{tid}").json()["status"] == "queued"
    assert client.post("/api/v1/jobs/search", json={"q": "python"}).json()["total"] == 0


def test_saved_search_can_be_changed_previewed_and_removed(client, make_user, db):
    h, _ = make_user()
    _job(db)
    sid = client.post(
        "/api/v1/me/searches", headers=h, json={"name": "py", "params": {"q": "python"}, "alert_frequency": "off"}
    ).json()["id"]
    assert client.patch(f"/api/v1/me/searches/{sid}", headers=h, json={"name": "Python"}).json()["name"] == "Python"
    assert client.get(f"/api/v1/me/searches/{sid}/preview", headers=h).json()["total"] == 1
    assert client.delete(f"/api/v1/me/searches/{sid}", headers=h).status_code == 204


def test_admin_adds_a_company_and_changes_a_user(client, make_user, db):
    h, _ = make_user("admin@example.com")
    assert (
        client.post(
            "/api/v1/admin/companies", headers=h, json={"name": "Added Co", "website": "https://added.nl"}
        ).json()["name"]
        == "Added Co"
    )
    make_user("second@example.com")
    other = db.query(User).filter_by(email="second@example.com").one()
    assert client.patch(f"/api/v1/admin/users/{other.id}", headers=h, json={"is_active": False}).json() == {"ok": True}


def test_cv_tools(client, make_user, db, monkeypatch):
    h, _ = make_user()
    jid = _job(db)
    assert client.get("/api/v1/cv/compilers", headers=h).status_code == 200
    assert (
        client.post("/api/v1/cv/parse", headers=h, json={"text": "Ada\nada@example.com\nSkills\nPython"}).json()[
            "source"
        ]
        == "text"
    )
    latex = client.post("/api/v1/cv/latex", headers=h, json={"cv": CV}).json()["latex"]
    assert client.post("/api/v1/cv/parse", headers=h, json={"latex": latex}).json()["source"] == "latex"
    _compiled(monkeypatch)
    assert base64.b64decode(client.post("/api/v1/cv/pdf", headers=h, json={"cv": CV}).json()["pdf_b64"]) == b"%PDF-1.4"
    monkeypatch.setattr(settings, "anthropic_api_key", "test-key")
    monkeypatch.setattr(
        cvmod,
        "_anthropic_ask",
        lambda key, model: (
            lambda system, user: (
                '{"summary": "Python developer", "sections": {}, "gaps": [], "notes": "", "fit": "strong"}'
            )
        ),
    )
    r = client.post("/api/v1/cv/ai-tailor", headers=h, json={"cv": CV, "job_id": jid, "consent": True})
    assert r.status_code == 200, r.text


def test_tailoring_settings_and_pdf(client, make_user, db, monkeypatch):
    h, _ = make_user()
    jid = _job(db)
    assert client.get("/api/v1/me/tailor/auto", headers=h).json()["on"] is False
    assert client.put(f"/api/v1/me/tailor/{jid}", headers=h, json={"cv": CV}).status_code == 200
    _compiled(monkeypatch)
    assert client.post(f"/api/v1/me/tailor/{jid}/pdf", headers=h, json={}).json()["engine"] == "local:test"


def test_ai_model_and_mailbox_tests(client, make_user, db, monkeypatch):
    h, _ = make_user()
    assert (
        client.put("/api/v1/ai/settings", headers=h, json={"provider": "ollama", "model": "llama3"}).status_code == 200
    )
    monkeypatch.setattr(llm, "complete", lambda *a, **k: "ok")
    assert client.post("/api/v1/ai/test", headers=h).json()["ok"] is True
    account = MailAccount(
        user_id=db.query(User).one().id,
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
    db.commit()
    monkeypatch.setattr(gm, "test", lambda token: {"ok": True, "messages": 3})
    assert client.post(f"/api/v1/mail/accounts/{account.id}/test", headers=h).json() == {"ok": True, "messages": 3}
    assert client.delete(f"/api/v1/mail/accounts/{account.id}", headers=h).status_code == 204
