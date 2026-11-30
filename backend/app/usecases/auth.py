"""What the /auth endpoints do. No web framework here: routes call these."""

from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.core.errors import AppError
from app.models import User
from app.repositories import users as user_repo
from app.schemas.auth import PasswordChangeIn, ProfileIn, UserOut
from app.services import alert_service
from app.services import firebase_service as fb

COOKIE = "refresh_token"


def _flush_mail():
    from app.core.db import SessionLocal

    with SessionLocal() as s:
        alert_service.send_outbox(s)


def me(user: User):
    return user


def update_profile(body: ProfileIn, user: User, db: Session):
    from app.crawler import sectors

    d = body.model_dump(exclude_unset=True, exclude_none=True)
    if "sectors" in d:
        d["sectors"] = [x for x in dict.fromkeys(d["sectors"]) if x in sectors.SECTORS]
    from app.crawler import places

    if "countries" in d:
        d["countries"] = [c for c in dict.fromkeys(x.upper() for x in d["countries"]) if c in places.COUNTRIES]
    if "regions" in d:
        d["regions"] = [r for r in dict.fromkeys(d["regions"]) if r in places.REGIONS and r != "world"]
    if "work_modes" in d:
        d["work_modes"] = [m for m in dict.fromkeys(d["work_modes"]) if m in ("onsite", "hybrid", "remote")]
    if "countries" in d and d["countries"]:
        d["country"] = d["countries"][0]
    for k in ("skills", "titles", "cities", "keywords"):
        if k in d:
            d[k] = [x.strip()[:80] for x in dict.fromkeys(d[k]) if x and x.strip()]
    if "prefs" in d:
        d["prefs"] = {
            **(user.profile or {}).get("prefs", {}),
            **{k: v for k, v in d["prefs"].items() if isinstance(k, str) and len(k) <= 40},
        }
    if len(str(d.get("prefs", ""))) > 4000:
        raise AppError(400, "preferences are too large")
    user.profile = {**(user.profile or {}), **d}
    db.commit()
    from app.services import focus_service, policy_service

    focus_service.reset()
    policy_service._cache["v"] = None  # what the crawler collects follows your choices
    out = UserOut.model_validate(user)
    if "countries" in d or "regions" in d:  # your places drive the crawler
        from app.services import coverage_service

        try:
            out.crawl = coverage_service.ensure(db, user)
        except ValueError:
            out.crawl = None
    return out


def change_password(body: PasswordChangeIn, user: User, db: Session):
    if settings.firebase_on:
        fb.change_password(user, body.current_password, body.new_password)
        return
    if not security.verify_password(body.current_password, user.password_hash):
        raise AppError(400, "current password is wrong")
    user.password_hash = security.hash_password(body.new_password)
    db.commit()


def auth_config(db: Session):
    return {
        "google_client_id": (settings.google_ids or [None])[0],
        "provider": "firebase" if settings.firebase_on else "local",
        "first_run": not user_repo.any_exists(db),
    }  # a fresh install: the web app opens its guide
