"""Case operations: receive a submission, add documents, record a decision."""

import uuid
from datetime import datetime, timedelta

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from . import audit, document_stages, jobs
from .config import Settings
from .models import (
    Case,
    Decision,
    DecisionAction,
    Document,
    Stage,
    Submission,
    SubmissionStatus,
    User,
    inr_to_paise,
    utcnow,
)
from .pipeline import PROCESS_SUBMISSION
from .schemas import DecisionIn
from .storage import Storage
from .uploads import CheckedUpload

FINAL = (SubmissionStatus.APPROVED, SubmissionStatus.REFERRED)
STATUS_AFTER = {
    DecisionAction.APPROVE: SubmissionStatus.APPROVED,
    DecisionAction.QUERY: SubmissionStatus.QUERY_RAISED,
    DecisionAction.REFER_TO_CLAIMS_REVIEW: SubmissionStatus.REFERRED,
}


def new_case_ref() -> str:
    return "C-" + uuid.uuid4().hex[:8].upper()


def require_open(session: Session, case_id: uuid.UUID) -> None:
    case = session.get(Case, case_id, populate_existing=True, with_for_update=True)
    if case is None or case.removed_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found")
    if case.closed_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "This case is closed")


def end_case(session: Session, case: Case, actor: User, *, remove: bool = False) -> None:
    session.refresh(case, with_for_update=True)
    if case.removed_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Case not found")
    if case.closed_at is not None and not remove:
        return
    now = utcnow()
    case.closed_at = case.closed_at or now
    if remove:
        case.removed_at = now
    audit.record(
        session,
        "case.removed" if remove else "case.closed",
        "case",
        case.id,
        case_id=case.id,
        actor=actor,
    )
    session.flush()


def deadline_for(stage: Stage, received_at: datetime, settings: Settings) -> datetime:
    minutes = (
        settings.pre_auth_deadline_minutes
        if stage is Stage.PRE_AUTH
        else settings.discharge_deadline_minutes
    )
    return received_at + timedelta(minutes=minutes)


def _store_documents(
    storage: Storage, submission: Submission, uploads: list[CheckedUpload]
) -> list[Document]:
    """Save the files and return their records, not yet added to the session. Callers do
    this before the session writes anything: database-backed storage saves through its own
    connection, and SQLite allows only one writer at a time."""
    documents = []
    for upload in uploads:
        document_id = uuid.uuid4()
        key = f"{submission.case_id}/{submission.id}/{document_id}{upload.extension}"
        storage.save(key, upload.data)
        document = Document(
            id=document_id,
            submission_id=submission.id,
            filename=upload.filename,
            content_type=upload.content_type,
            size_bytes=len(upload.data),
            sha256=upload.sha256,
            storage_key=key,
        )
        documents.append(document)
    return documents


def _queue_processing(session: Session, submission: Submission, settings: Settings) -> None:
    jobs.enqueue(
        session,
        PROCESS_SUBMISSION,
        {"submission_id": str(submission.id)},
        max_attempts=settings.job_max_attempts,
    )


def create_submission(
    session: Session,
    storage: Storage,
    settings: Settings,
    case: Case,
    stage: Stage,
    uploads: list[CheckedUpload],
    actor: User,
    *,
    new_case: bool = False,
) -> Submission:
    if not new_case:
        require_open(session, case.id)
    document_stages.check_filenames(uploads, stage)
    received_at = utcnow()
    submission = Submission(
        id=uuid.uuid4(),
        case_id=case.id,
        stage=stage,
        status=SubmissionStatus.RECEIVED,
        received_at=received_at,
        deadline_at=deadline_for(stage, received_at, settings),
    )
    documents = _store_documents(storage, submission, uploads)
    if new_case:
        session.add(case)
        session.flush()
        audit.record(session, "case.created", "case", case.id, case_id=case.id, actor=actor)
    session.add(submission)
    session.flush()
    session.add_all(documents)
    _queue_processing(session, submission, settings)
    audit.record(
        session,
        "submission.received",
        "submission",
        submission.id,
        case_id=case.id,
        actor=actor,
        detail={
            "stage": stage.value,
            "received_at": received_at.isoformat(),
            "deadline_at": submission.deadline_at.isoformat(),
            "documents": [{"filename": d.filename, "sha256": d.sha256} for d in documents],
        },
    )
    session.flush()
    return submission


def create_case(
    session: Session,
    storage: Storage,
    settings: Settings,
    stage: Stage,
    uploads: list[CheckedUpload],
    actor: User,
    **details: str | None,
) -> Case:
    case = Case(id=uuid.uuid4(), ref=new_case_ref(), created_by=actor.id, **details)
    create_submission(session, storage, settings, case, stage, uploads, actor, new_case=True)
    return case


def add_documents(
    session: Session,
    storage: Storage,
    settings: Settings,
    submission: Submission,
    uploads: list[CheckedUpload],
    actor: User,
) -> Submission:
    """More documents for an open submission, usually the hospital's reply to a query.

    The submission is read again from the start. Its deadline does not move.
    """
    require_open(session, submission.case_id)
    if submission.status in FINAL:
        raise HTTPException(status.HTTP_409_CONFLICT, "This submission is already decided")
    document_stages.check_filenames(uploads, submission.stage)
    documents = _store_documents(storage, submission, uploads)
    session.add_all(documents)
    submission.status = SubmissionStatus.RECEIVED
    _queue_processing(session, submission, settings)
    audit.record(
        session,
        "submission.documents_added",
        "submission",
        submission.id,
        case_id=submission.case_id,
        actor=actor,
        detail={"documents": [{"filename": d.filename, "sha256": d.sha256} for d in documents]},
    )
    session.flush()
    return submission


def decide(session: Session, submission: Submission, data: DecisionIn, actor: User) -> Decision:
    """Record a person's decision.

    A reviewer can decide at any point before a final decision, including while the
    machine is still processing or after it failed: the person is never blocked by it.
    There is no reject action; a refusal is referred to the Claims Review Committee.
    """
    require_open(session, submission.case_id)
    if submission.status in FINAL:
        raise HTTPException(status.HTTP_409_CONFLICT, "This submission is already decided")
    decision = Decision(
        submission_id=submission.id,
        action=data.action,
        approved_paise=(
            inr_to_paise(data.approved_amount_inr) if data.approved_amount_inr is not None else None
        ),
        note=(data.note or "").strip() or None,
        decided_by=actor.id,
    )
    session.add(decision)
    before = submission.status
    submission.status = STATUS_AFTER[data.action]
    audit.record(
        session,
        "submission.decided",
        "submission",
        submission.id,
        case_id=submission.case_id,
        actor=actor,
        detail={
            "action": data.action.value,
            "approved_amount_inr": (
                str(data.approved_amount_inr) if data.approved_amount_inr is not None else None
            ),
            "status_before": before.value,
            "status_after": submission.status.value,
            "recommended_amount_inr": (
                str(submission.recommended_amount_inr)
                if submission.recommended_paise is not None
                else None
            ),
            "decided_after_deadline": utcnow() > submission.deadline_at,
        },
    )
    session.flush()
    return decision
