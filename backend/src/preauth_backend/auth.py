"""Who is making the request, and what their role allows.

Phase 2 has development sign-in only: the X-Dev-User header names a seeded user. It is
refused unless the app runs locally or under test. Phase 6 replaces `current_user` with
verification of a Supabase sign-in token; the role checks below stay the same.
"""

from typing import Annotated

from fastapi import Depends, Header, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from .config import Settings, get_settings
from .db import get_session
from .models import Role, User

DEV_ENVIRONMENTS = {"local", "test"}
DEFAULT_DEV_USER = "officer@example.test"

STAFF = (Role.MEDICAL_OFFICER, Role.SUPERVISOR, Role.ADMIN)
REVIEWERS = (Role.MEDICAL_OFFICER, Role.SUPERVISOR)
UPLOADERS = (Role.HOSPITAL_DESK, *STAFF)


def dev_auth_allowed(settings: Settings) -> bool:
    return settings.auth_mode == "dev" and settings.environment in DEV_ENVIRONMENTS


def current_user(
    session: Annotated[Session, Depends(get_session)],
    settings: Annotated[Settings, Depends(get_settings)],
    x_dev_user: Annotated[str | None, Header()] = None,
) -> User:
    if not dev_auth_allowed(settings):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Sign-in is not configured")
    email = x_dev_user or DEFAULT_DEV_USER
    user = session.scalar(select(User).where(User.email == email, User.is_active))
    if user is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, f"Unknown user {email}")
    return user


def require(*roles: Role):
    def dependency(user: Annotated[User, Depends(current_user)]) -> User:
        if user.role not in roles:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "Your role does not allow this")
        return user

    return dependency
