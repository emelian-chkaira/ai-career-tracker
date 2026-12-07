"""The user's Outreach row as a plain dict.

{ "settings": {"daily_cap", "signature", "hunter_key_enc", "tavily_key_enc", "zerobounce_key_enc"},
  "contacts": {"<company_id>": {"found_at", "domain", "emails": [...], "notes": [...], "links": [...]}},
  "messages": [{"id", "company_id", "company", "to", "subject", "body", "status": "sent"|"draft", ...}],
  "batch": the company list, "template": {"subject", "body"}, "filters": the last search, "checked": {address: verdict} }"""

import contextlib
import copy
import datetime as dt

from app.core.db import SessionLocal
from app.core.secretbox import unseal
from app.models import UserOutreach
from app.repositories import outreach as repo

DEFAULTS = {"daily_cap": 15, "signature": ""}


def _shape(data: dict) -> dict:
    data["settings"] = {**DEFAULTS, **data.get("settings", {})}
    data.setdefault("contacts", {})
    data.setdefault("messages", [])
    return data


def load(user_id) -> dict:
    with SessionLocal() as db:
        row = db.get(UserOutreach, user_id)
        return _shape(copy.deepcopy(row.data) if row else {})


@contextlib.contextmanager
def edit(user_id):
    """with store.edit(user_id) as d: read, change and write back while the row is locked."""
    with SessionLocal() as db:
        row = repo.locked_row(db, user_id)
        data = _shape(copy.deepcopy(row.data))
        yield data
        row.data = data
        db.commit()


def set_cv(user_id, name: str | None, pdf: bytes | None) -> None:
    with SessionLocal() as db:
        row = repo.locked_row(db, user_id)
        row.cv_name, row.cv_pdf = name, pdf
        db.commit()


def cv(user_id) -> tuple[str, bytes] | None:
    with SessionLocal() as db:
        row = db.get(UserOutreach, user_id)
        return (row.cv_name or "CV.pdf", row.cv_pdf) if row and row.cv_pdf else None


def key(user_id, service: str) -> str | None:
    """The saved key of "hunter", "tavily" or "zerobounce"."""
    return unseal(load(user_id)["settings"].get(f"{service}_key_enc"))


def now() -> str:
    return dt.datetime.now(dt.UTC).isoformat(timespec="seconds")


def parse(ts: str | None) -> dt.datetime | None:
    try:
        return dt.datetime.fromisoformat(ts) if ts else None
    except ValueError:
        return None


def sent_today(d: dict) -> int:
    today = dt.datetime.now(dt.UTC).date()
    return sum(
        1 for m in d["messages"] if m.get("status") == "sent" and (t := parse(m.get("sent_at"))) and t.date() == today
    )
