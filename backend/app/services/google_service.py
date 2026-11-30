"""Sign in with Google: verifies the ID token the client got from Google (signature via Google's public keys, audience, issuer, expiry)."""

import secrets

import jwt
from sqlalchemy.orm import Session

from app.core import security
from app.core.config import settings
from app.core.errors import AppError
from app.crawler.scoring import DEFAULT_PROFILE
from app.models import User
from app.repositories import users as users_repo
from app.services import auth_service
from app.services.account_service import now

_jwks = jwt.PyJWKClient("https://www.googleapis.com/oauth2/v3/certs", cache_keys=True)


def verify_id_token(credential: str) -> dict:
    if not settings.google_ids:
        raise AppError(404, "Google sign-in is not configured")
    try:
        key = _jwks.get_signing_key_from_jwt(credential).key
        claims = jwt.decode(
            credential,
            key,
            algorithms=["RS256"],
            audience=settings.google_ids,
            issuer=["https://accounts.google.com", "accounts.google.com"],
            options={"require": ["exp", "iss", "aud", "sub"]},
        )
    except Exception as err:
        raise AppError(401, "Google sign-in failed") from err
    if not claims.get("email") or claims.get("email_verified") is not True:
        raise AppError(401, "your Google email is not verified")
    return claims


def drop_unproven_access(db: Session, u: User) -> None:
    """Nobody had confirmed this address, so whoever created the account may not own it. Google now proves who does:
    the old password and every open session stop working. ("Forgot password" sets a new one.)"""
    u.password_hash = security.hash_password(secrets.token_urlsafe(32))
    users_repo.revoke_tokens(db, u.id)


def sign_in(db: Session, credential: str) -> User:
    c = verify_id_token(credential)
    email = c["email"].lower()
    u = users_repo.by_email(db, email)
    if u:
        if not u.is_active:
            raise AppError(401, "account disabled")
        if not u.email_verified:
            drop_unproven_access(db, u)
        u.email_verified_at = u.email_verified_at or now()  # Google vouches for the address
    else:
        if not settings.allow_registration:
            raise AppError(403, "registration is closed")
        u = User(
            email=email,
            name=(c.get("name") or "")[:120],
            password_hash=security.hash_password(
                secrets.token_urlsafe(32)
            ),  # unusable random password; "forgot password" can set one
            role=auth_service.role_for(db, email),
            profile=dict(DEFAULT_PROFILE),
            email_verified_at=now(),
        )
        db.add(u)
    u.last_login_at = now()
    db.commit()
    return u
