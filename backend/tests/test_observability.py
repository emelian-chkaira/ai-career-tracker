"""Request ids, the answer to an unexpected error, and secrets kept out of the log."""

from app.core import observability
from app.usecases import about


def test_every_answer_has_a_request_id(client):
    assert len(client.get("/healthz").headers["x-request-id"]) == 32
    assert client.get("/healthz", headers={"X-Request-ID": "abc-123"}).headers["x-request-id"] == "abc-123"
    assert (
        client.get("/healthz", headers={"X-Request-ID": "two words <script>"}).headers["x-request-id"]
        != "two words <script>"
    )


def test_unexpected_error_is_logged_and_not_leaked(client, monkeypatch, caplog):
    monkeypatch.setattr(about, "version", lambda: 1 / 0)
    r = client.get("/api/v1/version", headers={"X-Request-ID": "boom-1"})
    assert r.status_code == 500 and r.json()["request_id"] == "boom-1"
    assert "ZeroDivisionError" not in r.text
    assert any("unhandled error on GET /api/v1/version" in m for m in caplog.messages)


def test_secrets_are_redacted():
    text = observability.redact(
        "login password=hunter2 Authorization: Bearer abc.def api_key='sk-1' url?code=4/xyz&state=ok"
    )
    for secret in ("hunter2", "abc.def", "sk-1", "4/xyz"):
        assert secret not in text
    assert "state=ok" in text
