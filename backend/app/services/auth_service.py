import datetime as dt
import uuid

from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.core.errors import AppError
from app.crawler.scoring import DEFAULT_PROFILE
from app.models import RefreshToken, User
from app.repositories import users as users_repo


def role_for(db: Session, email: str) -> str:
    """admin if listed in CAREERS_ADMIN_EMAILS, or if this is a fresh install without any admin yet (CAREERS_FIRST_USER_ADMIN)."""
    if email in settings.admin_list:
        return "admin"
    if settings.first_user_admin and not users_repo.admin_exists(db):
        return "admin"
    return "user"


def register(db: Session, email: str, password: str, name: str = "") -> User:
    if not settings.allow_registration:
        raise AppError(403, "registration is closed")
    email = email.strip().lower()
    if users_repo.by_email(db, email):
        raise AppError(409, "an account with this email already exists")
    role = role_for(db, email)
    u = User(
        email=email,
        password_hash=security.hash_password(password),
        name=name.strip(),
        role=role,
        profile=dict(DEFAULT_PROFILE),
    )
    db.add(u)
    db.commit()
    return u


def authenticate(db: Session, email: str, password: str) -> User:
    u = users_repo.by_email(db, email.strip().lower())
    ok = (
        security.verify_password(password, u.password_hash)
        if u
        else security.verify_password(password, security.hash_password("x"))
    )  # constant-ish time
    if not u or not ok or not u.is_active:
        raise AppError(401, "invalid email or password")
    if settings.require_verified_email and not u.email_verified:
        raise AppError(403, "please confirm your email first (check your inbox)")
    u.last_login_at = dt.datetime.now(dt.UTC)
    db.commit()
    return u


def issue_tokens(db: Session, user: User, family: uuid.UUID | None = None) -> tuple[str, str]:
    raw, h = security.new_refresh_token()
    db.add(
        RefreshToken(
            user_id=user.id,
            family=family or uuid.uuid4(),
            token_hash=h,
            expires_at=dt.datetime.now(dt.UTC) + dt.timedelta(days=settings.refresh_ttl_days),
        )
    )
    db.commit()
    return security.create_access_token(user.id, user.role), raw


def rotate(db: Session, raw: str) -> tuple[User, str, str]:
    """Exchange a refresh token for a new pair. Re-use of an already-rotated token revokes the entire family (theft detection)."""
    rt = users_repo.refresh_token(db, security.hash_refresh(raw))
    now = dt.datetime.now(dt.UTC)
    if not rt or rt.expires_at < now:
        raise AppError(401, "invalid refresh token")
    if rt.revoked:
        users_repo.revoke_family(db, rt.family)
        db.commit()
        raise AppError(401, "refresh token re-use detected; please sign in again")
    user = db.get(User, rt.user_id)
    if not user or not user.is_active:
        raise AppError(401, "account disabled")
    rt.revoked = True
    db.commit()
    access, new_raw = issue_tokens(db, user, family=rt.family)
    return user, access, new_raw


def revoke(db: Session, raw: str | None):
    if not raw:
        return
    rt = users_repo.refresh_token(db, security.hash_refresh(raw))
    if rt:
        users_repo.revoke_family(db, rt.family)
        db.commit()
