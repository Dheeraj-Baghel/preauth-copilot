"""Shared request dependencies."""

import uuid
from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..config import Settings, get_settings
from ..db import get_session
from ..models import Case, Submission
from ..storage import Storage, get_storage

SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
StorageDep = Annotated[Storage, Depends(get_storage)]


def get_case(case_id: uuid.UUID, session: SessionDep) -> Case:
    case = session.get(Case, case_id)
    if case is None or case.removed_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found")
    return case


def get_submission_locked(submission_id: uuid.UUID, session: SessionDep) -> Submission:
    """Load a submission for changing. The row is locked on Postgres so two reviewers
    cannot decide the same submission at once."""
    submission = session.get(Submission, submission_id, with_for_update=True)
    if submission is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Submission not found")
    return submission


CaseDep = Annotated[Case, Depends(get_case)]
LockedSubmissionDep = Annotated[Submission, Depends(get_submission_locked)]
