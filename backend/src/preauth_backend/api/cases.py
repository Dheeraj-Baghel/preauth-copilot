"""Cases, submissions, documents and decisions."""

import uuid
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Form,
    HTTPException,
    Query,
    Response,
    UploadFile,
    status,
)
from sqlalchemy import func, select
from sqlalchemy.orm import selectinload

from .. import audit, cases, jobs
from ..auth import REVIEWERS, STAFF, UPLOADERS, require
from ..models import (
    AuditEvent,
    Case,
    Document,
    ExtractedField,
    Lane,
    Policy,
    Stage,
    Submission,
    SubmissionStatus,
    User,
    utcnow,
)
from ..pipeline import RECHECK_SUBMISSION
from ..schemas import (
    AuditEventOut,
    CaseOut,
    DecisionIn,
    DecisionOut,
    FieldCorrection,
    FieldOut,
    Inbox,
    InboxItem,
    SubmissionOut,
)
from ..uploads import check_uploads
from .deps import CaseDep, LockedSubmissionDep, SessionDep, SettingsDep, StorageDep

router = APIRouter(tags=["cases"])

Uploader = Annotated[User, Depends(require(*UPLOADERS))]
Staff = Annotated[User, Depends(require(*STAFF))]
Reviewer = Annotated[User, Depends(require(*REVIEWERS))]
Files = Annotated[list[UploadFile], File(description="PDF, JPEG or PNG documents")]
OptionalText = Annotated[str | None, Form(max_length=160)]


@router.post("/cases", response_model=CaseOut, status_code=status.HTTP_201_CREATED)
def create_case(
    session: SessionDep,
    storage: StorageDep,
    settings: SettingsDep,
    user: Uploader,
    files: Files,
    stage: Annotated[Stage, Form()] = Stage.PRE_AUTH,
    policy_id: OptionalText = None,
    policy_number: OptionalText = None,
    member_id: OptionalText = None,
    patient_name: OptionalText = None,
    hospital_id: OptionalText = None,
):
    """Open a case with its first submission. The deadline clock starts now."""
    uploads = check_uploads(files, settings)
    if policy_id is not None and session.get(Policy, policy_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"Unknown policy {policy_id}")
    return cases.create_case(
        session,
        storage,
        settings,
        stage,
        uploads,
        user,
        policy_id=policy_id,
        policy_number=policy_number,
        member_id=member_id,
        patient_name=patient_name,
        hospital_id=hospital_id,
    )


@router.post(
    "/cases/{case_id}/submissions",
    response_model=SubmissionOut,
    status_code=status.HTTP_201_CREATED,
)
def create_submission(
    case: CaseDep,
    session: SessionDep,
    storage: StorageDep,
    settings: SettingsDep,
    user: Uploader,
    files: Files,
    stage: Annotated[Stage, Form()],
):
    """A further submission on a case, for example the discharge request."""
    uploads = check_uploads(files, settings)
    return cases.create_submission(session, storage, settings, case, stage, uploads, user)


@router.post("/submissions/{submission_id}/documents", response_model=SubmissionOut)
def add_documents(
    submission: LockedSubmissionDep,
    session: SessionDep,
    storage: StorageDep,
    settings: SettingsDep,
    user: Uploader,
    files: Files,
):
    """More documents for an open submission, such as the reply to a query."""
    uploads = check_uploads(files, settings)
    return cases.add_documents(session, storage, settings, submission, uploads, user)


@router.get("/submissions", response_model=Inbox)
def inbox(
    session: SessionDep,
    _: Staff,
    status_in: Annotated[list[SubmissionStatus] | None, Query(alias="status")] = None,
    stage: Stage | None = None,
    lane: Lane | None = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """The reviewer's work list, most urgent deadline first."""
    conditions = [Submission.case.has(Case.removed_at.is_(None))]
    if status_in:
        conditions.append(Submission.status.in_(status_in))
    if stage:
        conditions.append(Submission.stage == stage)
    if lane:
        conditions.append(Submission.lane == lane)
    total = session.scalar(select(func.count()).select_from(Submission).where(*conditions))
    rows = session.scalars(
        select(Submission)
        .where(*conditions)
        .options(selectinload(Submission.case), selectinload(Submission.documents))
        .order_by(Submission.deadline_at, Submission.id)
        .limit(limit)
        .offset(offset)
    ).all()
    now = utcnow()
    items = [
        InboxItem(
            **SubmissionOut.model_validate(s).model_dump(),
            case_ref=s.case.ref,
            case_closed_at=s.case.closed_at,
            patient_name=s.case.patient_name,
            hospital_id=s.case.hospital_id,
            policy_id=s.case.policy_id,
            document_count=len(s.documents),
            seconds_to_deadline=int((s.deadline_at - now).total_seconds()),
            reasons=((s.summary or {}).get("checks") or {}).get("routing_reasons", []),
            unconfirmed_facts=((s.summary or {}).get("checks") or {}).get("unconfirmed_facts", []),
        )
        for s in rows
    ]
    return Inbox(total=total, items=items)


@router.get("/cases/{case_id}", response_model=CaseOut)
def read_case(case: CaseDep, _: Staff):
    return case


@router.post("/cases/{case_id}/close", response_model=CaseOut)
def close_case(case: CaseDep, session: SessionDep, user: Reviewer):
    cases.end_case(session, case, user)
    return case


@router.delete("/cases/{case_id}", status_code=status.HTTP_204_NO_CONTENT)
def remove_case(case: CaseDep, session: SessionDep, user: Reviewer):
    """Hide a case without deleting its records or audit trail."""
    cases.end_case(session, case, user, remove=True)


@router.get("/cases/{case_id}/audit", response_model=list[AuditEventOut])
def read_audit(case: CaseDep, session: SessionDep, _: Staff):
    return session.scalars(
        select(AuditEvent).where(AuditEvent.case_id == case.id).order_by(AuditEvent.id)
    ).all()


@router.get("/documents/{document_id}/file")
def read_document_file(document_id: uuid.UUID, session: SessionDep, storage: StorageDep, _: Staff):
    document = session.get(Document, document_id)
    if document is None or document.submission.case.removed_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Document not found")
    return Response(
        storage.read(document.storage_key),
        media_type=document.content_type,
        headers={
            "Content-Disposition": f'inline; filename="{document.filename}"',
            "X-Content-Type-Options": "nosniff",
            "Cache-Control": "private, no-store",
        },
    )


@router.post(
    "/submissions/{submission_id}/decision",
    response_model=DecisionOut,
    status_code=status.HTTP_201_CREATED,
)
def decide(submission: LockedSubmissionDep, data: DecisionIn, session: SessionDep, user: Reviewer):
    """Record a reviewer's decision: approve an amount, query the hospital, or refer."""
    return cases.decide(session, submission, data, user)


@router.patch("/fields/{field_id}", response_model=FieldOut)
def correct_field(field_id: uuid.UUID, data: FieldCorrection, session: SessionDep, user: Reviewer):
    """A reviewer corrects a value the reader got wrong or could not confirm.

    The original reading is kept. The checks are run again with the corrected value.
    """
    item = session.get(ExtractedField, field_id)
    if item is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Field not found")
    document = session.get(Document, item.document_id)
    submission = session.get(Submission, document.submission_id, with_for_update=True)
    cases.require_open(session, submission.case_id)
    if submission.status in cases.FINAL:
        raise HTTPException(status.HTTP_409_CONFLICT, "This submission is already decided")
    before = item.corrected_value if item.corrected_by else item.value
    item.corrected_value = data.value.strip()
    item.corrected_by = user.id
    item.corrected_at = utcnow()
    audit.record(
        session,
        "field.corrected",
        "field",
        item.id,
        case_id=submission.case_id,
        actor=user,
        detail={
            "name": item.name,
            "read_status": item.status.value,
            "changed": before != item.corrected_value,
        },
    )
    jobs.enqueue(session, RECHECK_SUBMISSION, {"submission_id": str(submission.id)})
    session.flush()
    return item
