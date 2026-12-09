"""Policy products and their structured rules."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select

from .. import audit
from ..auth import STAFF, require
from ..models import Policy, Role, User, utcnow
from ..schemas import PolicyDetail, PolicyOut
from .deps import SessionDep

router = APIRouter(prefix="/policies", tags=["policies"])

Staff = Annotated[User, Depends(require(*STAFF))]
PolicyAdmin = Annotated[User, Depends(require(Role.ADMIN, Role.SUPERVISOR))]


def _get(session, policy_id: str) -> Policy:
    policy = session.get(Policy, policy_id)
    if policy is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Policy not found")
    return policy


@router.get("", response_model=list[PolicyOut])
def list_policies(session: SessionDep, _: Staff):
    return session.scalars(select(Policy).order_by(Policy.id)).all()


@router.get("/{policy_id}", response_model=PolicyDetail)
def read_policy(policy_id: str, session: SessionDep, _: Staff):
    return _get(session, policy_id)


@router.post("/{policy_id}/verify", response_model=PolicyOut)
def verify_policy(policy_id: str, session: SessionDep, user: PolicyAdmin):
    """A person confirms the structured rules match the policy wording."""
    policy = _get(session, policy_id)
    policy.rules_verified_at = utcnow()
    policy.rules_verified_by = user.id
    audit.record(session, "policy.rules_verified", "policy", policy.id, actor=user)
    return policy
