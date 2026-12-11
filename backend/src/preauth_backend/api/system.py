"""Who am I, page images for the viewer, and the dashboard numbers."""

import uuid
from collections import deque
from statistics import median
from threading import Lock
from time import monotonic
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import audit, reading
from ..auth import (
    STAFF,
    current_user,
    dev_auth_allowed,
    issue_demo_token,
    require,
    sign_in_mode,
    valid_demo_password,
)
from ..cases import FINAL
from ..models import (
    DecisionAction,
    Document,
    ExtractedField,
    FieldStatus,
    ModelCall,
    Submission,
    User,
    utcnow,
)
from ..schemas import DemoSession, DemoSignIn, Metrics, SignInOptions, UserOut
from .deps import SessionDep, SettingsDep, StorageDep

router = APIRouter(tags=["system"])
Staff = Annotated[User, Depends(require(*STAFF))]
_login_attempts: deque[float] = deque()
_login_lock = Lock()


@router.get("/me", response_model=UserOut)
def me(user: Annotated[User, Depends(current_user)]):
    return user


@router.get("/auth/options", response_model=SignInOptions)
def sign_in_options(settings: SettingsDep):
    return SignInOptions(mode=sign_in_mode(settings))


@router.post("/auth/demo", response_model=DemoSession)
def demo_sign_in(data: DemoSignIn, session: SessionDep, settings: SettingsDep):
    """Exchange a pre-provisioned demo account's credentials for a signed session."""
    if sign_in_mode(settings) != "demo":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    with _login_lock:
        now = monotonic()
        while _login_attempts and _login_attempts[0] <= now - 60:
            _login_attempts.popleft()
        if len(_login_attempts) >= 30:
            raise HTTPException(429, "Too many sign-in attempts. Try again in a minute.")
        _login_attempts.append(now)
    email = data.email.strip().lower()
    user = None
    if valid_demo_password(settings, email, data.password):
        user = session.scalar(select(User).where(User.email == email, User.is_active))
    if user is None:
        raise HTTPException(401, "Incorrect email or password")
    token, expires = issue_demo_token(user, settings)
    audit.record(session, "demo.signed_in", "user", user.id, actor=user)
    return DemoSession(token=token, expires_at=expires, user=UserOut.model_validate(user))


@router.get("/dev/users", response_model=list[UserOut])
def dev_users(session: SessionDep, settings: SettingsDep):
    """The seeded accounts, for the development sign-in screen only."""
    if not dev_auth_allowed(settings):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Not found")
    return session.scalars(select(User).where(User.is_active).order_by(User.role)).all()


@router.get("/documents/{document_id}/pages/{number}")
def page_image(
    document_id: uuid.UUID, number: int, session: SessionDep, storage: StorageDep, _: Staff
):
    """One page as an image, at the size the evidence boxes were measured on."""
    document = session.get(Document, document_id)
    if (
        document is None
        or document.submission.case.removed_at is not None
        or number < 1
        or number > (document.page_count or 1)
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Page not found")
    try:
        image, mime = reading.render(
            storage.read(document.storage_key), document.content_type, number
        )
    except reading.ReadError:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "Page cannot be shown") from None
    return Response(
        image,
        media_type=mime,
        headers={"Cache-Control": "private, max-age=300", "X-Content-Type-Options": "nosniff"},
    )


def _minutes(later, earlier) -> float:
    return (later - earlier).total_seconds() / 60


@router.get("/metrics", response_model=Metrics)
def metrics(session: SessionDep, _: Staff):
    submissions = session.scalars(
        select(Submission).options(selectinload(Submission.decisions))
    ).all()
    now = utcnow()
    open_ = [s for s in submissions if s.status not in FINAL and not s.case.closed_at]
    lanes: dict[str, int] = {}
    for s in open_:
        key = s.lane.value if s.lane else "NOT_CHECKED"
        lanes[key] = lanes.get(key, 0) + 1
    final = [(s, s.decisions[-1]) for s in submissions if s.status in FINAL and s.decisions]
    approvals = [(s, d) for s, d in final if d.action is DecisionAction.APPROVE]
    to_recommendation = [
        _minutes(s.processed_at, s.received_at) for s in submissions if s.processed_at
    ]
    to_decision = [_minutes(d.created_at, s.received_at) for s, d in final]

    def count_fields(*conditions) -> int:
        return session.scalar(select(func.count()).select_from(ExtractedField).where(*conditions))

    calls = session.scalars(select(ModelCall)).all()
    live = [c for c in calls if c.outcome != "saved_answer"]
    answered = [c.seconds for c in live if c.outcome == "ok"]

    return Metrics(
        open=len(open_),
        open_by_lane=lanes,
        open_past_deadline=sum(s.deadline_at < now for s in open_),
        decided=len(final),
        decided_within_deadline=sum(d.created_at <= s.deadline_at for s, d in final),
        approvals=len(approvals),
        approvals_at_recommended_amount=sum(
            s.recommended_paise is not None and d.approved_paise == s.recommended_paise
            for s, d in approvals
        ),
        median_minutes_to_recommendation=(
            round(median(to_recommendation), 2) if to_recommendation else None
        ),
        median_minutes_to_decision=round(median(to_decision), 2) if to_decision else None,
        values_read=count_fields(),
        values_confirmed_by_both_readers=count_fields(ExtractedField.status == FieldStatus.AUTO),
        values_corrected_by_reviewer=count_fields(ExtractedField.corrected_by.is_not(None)),
        model_calls=len(live),
        model_calls_failed=sum(c.outcome != "ok" for c in live),
        model_answers_reused=len(calls) - len(live),
        median_model_seconds=round(median(answered), 2) if answered else None,
        model_prompt_tokens=sum(c.prompt_tokens or 0 for c in live),
        model_output_tokens=sum(c.output_tokens or 0 for c in live),
    )
