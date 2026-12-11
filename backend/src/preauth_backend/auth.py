"""Who is making the request, and what their role allows.

Two ways to sign in:

- "token": the request carries `Authorization: Bearer <token>`, a signed token from the
  sign-in provider (Supabase Auth signs with the project's secret, HS256). The token
  proves the email address; the role comes from our own users table, never from the
  token. This is the mode to deploy with.
  With DEMO_SIGN_IN on, our API issues tokens only after verifying a demo password.
- "dev": the X-Dev-User header names a seeded user. Only allowed when the app runs
  locally or under test; the app refuses to start with it anywhere else.
"""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from hmac import compare_digest
from typing import Annotated

import jwt
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .db import get_session
from .models import Role, User
from .seed import DEV_USERS

DEV_ENVIRONMENTS = {"local", "test"}

STAFF = (Role.MEDICAL_OFFICER, Role.SUPERVISOR, Role.ADMIN)
REVIEWERS = (Role.MEDICAL_OFFICER, Role.SUPERVISOR)
UPLOADERS = (Role.HOSPITAL_DESK, *STAFF)


def dev_auth_allowed(settings: Settings) -> bool:
    return settings.auth_mode == "dev" and settings.environment in DEV_ENVIRONMENTS


MIN_SECRET_LENGTH = 32
DEMO_ISSUER = "preauth-demo-password-v1"
DEMO_PASSWORD_SETTINGS = {
    Role.MEDICAL_OFFICER: "demo_officer_password",
    Role.SUPERVISOR: "demo_supervisor_password",
    Role.ADMIN: "demo_admin_password",
    Role.HOSPITAL_DESK: "demo_desk_password",
}
DEMO_ACCOUNTS = {email: role for email, _, role in DEV_USERS}


def check_auth_settings(settings: Settings) -> None:
    """Refuse to start with sign-in that is unsafe for where the app is running."""
    if settings.auth_mode == "dev":
        if settings.environment not in DEV_ENVIRONMENTS:
            raise RuntimeError("Development sign-in (AUTH_MODE=dev) is only allowed locally")
    elif settings.auth_mode == "token":
        if len(settings.auth_jwt_secret) < MIN_SECRET_LENGTH:
            raise RuntimeError("AUTH_MODE=token needs AUTH_JWT_SECRET of 32 characters or more")
    else:
        raise RuntimeError(f"Unknown AUTH_MODE {settings.auth_mode!r}")
    if settings.demo_sign_in and settings.auth_mode != "token":
        raise RuntimeError("DEMO_SIGN_IN needs AUTH_MODE=token")


def sign_in_mode(settings: Settings) -> str:
    """How the web app should offer sign-in: "dev", "demo", or "token" (a provider)."""
    if settings.auth_mode == "token":
        return "demo" if settings.demo_sign_in else "token"
    return "dev"


def valid_demo_password(settings: Settings, email: str, password: str) -> bool:
    """Verify a pre-provisioned demo login; the request never supplies its role."""
    role = DEMO_ACCOUNTS.get(email)
    setting = DEMO_PASSWORD_SETTINGS.get(role) if role is not None else None
    expected = getattr(settings, setting).get_secret_value() if setting else ""
    matches = compare_digest(sha256(password.encode()).digest(), sha256(expected.encode()).digest())
    return matches and len(expected) >= 12


def issue_demo_token(user: User, settings: Settings) -> tuple[str, datetime]:
    """A signed, expiring token for a demo account, checked like any other token."""
    expires = datetime.now(UTC) + timedelta(hours=settings.demo_token_hours)
    claims = {
        "iss": DEMO_ISSUER,
        "sub": str(user.id),
        "email": user.email,
        "aud": settings.auth_jwt_audience,
        "iat": datetime.now(UTC),
        "exp": expires,
    }
    return jwt.encode(claims, settings.auth_jwt_secret, algorithm="HS256"), expires


def email_from_token(authorization: str | None, settings: Settings) -> str:
    scheme, _, token = (authorization or "").partition(" ")
    if scheme.lower() != "bearer" or not token:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Sign in first", {"WWW-Authenticate": "Bearer"}
        )
    try:
        claims = jwt.decode(
            token,
            settings.auth_jwt_secret,
            algorithms=["HS256"],  # fixed: a token cannot choose a weaker check
            audience=settings.auth_jwt_audience,
            issuer=DEMO_ISSUER if settings.demo_sign_in else None,
            options={"require": ["exp", "aud", "email"]},
        )
    except jwt.PyJWTError:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED,
            "Your sign-in is not valid or has expired",
            {"WWW-Authenticate": "Bearer"},
        ) from None
    return str(claims["email"]).strip().lower()


def current_user(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    authorization: Annotated[str | None, Header()] = None,
    x_dev_user: Annotated[str | None, Header()] = None,
) -> User:
    if settings.auth_mode == "token":
        email = email_from_token(authorization, settings)
    elif dev_auth_allowed(settings):
        if not x_dev_user:  # even locally, nobody is signed in by default
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign in first")
        email = x_dev_user
    else:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign-in is not configured")
    user = session.scalar(select(User).where(User.email == email, User.is_active))
    if user is None:
        # Signed in, but not someone this insurer has given access to.
        raise HTTPException(status.HTTP_403_FORBIDDEN, "This account has no access")
    return user


def require(*roles: Role):
    def dependency(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role does not allow this")
        return user

    return dependency
