"""What the worker does with each kind of job.

Phase 2 has the first step only (inspect the files). Reading, the four checks and lane
routing are added as further steps in Phases 3 and 4.
"""

import io
import uuid
from collections.abc import Callable

from pypdf import PdfReader
from sqlalchemy.orm import Session

from . import audit
from .models import Document, Submission, SubmissionStatus, utcnow
from .storage import Storage

PROCESS_SUBMISSION = "process_submission"
IN_PROGRESS = (SubmissionStatus.RECEIVED, SubmissionStatus.PROCESSING)


def count_pages(document: Document, data: bytes) -> int | None:
    if document.content_type != "application/pdf":
        return 1
    try:
        return len(PdfReader(io.BytesIO(data), strict=False).pages)
    except Exception:
        return None  # damaged PDF: reported to the reviewer, not a reason to stop


def process_submission(session: Session, storage: Storage, payload: dict) -> None:
    submission = session.get(Submission, uuid.UUID(payload["submission_id"]))
    if submission is None or submission.status not in IN_PROGRESS:
        return  # deleted, or a person already decided while this was queued
    submission.status = SubmissionStatus.PROCESSING
    session.commit()

    unreadable = []
    pages = 0
    for document in submission.documents:
        document.page_count = count_pages(document, storage.read(document.storage_key))
        if document.page_count is None:
            unreadable.append(document.filename)
        else:
            pages += document.page_count

    session.refresh(submission, ["status"], with_for_update=True)
    if submission.status not in IN_PROGRESS:
        return
    submission.summary = {
        "steps": ["inspect_documents"],
        "pages": pages,
        "unreadable_documents": unreadable,
    }
    submission.status = SubmissionStatus.READY_FOR_REVIEW
    submission.processed_at = utcnow()
    audit.record(
        session,
        "submission.processed",
        "submission",
        submission.id,
        case_id=submission.case_id,
        detail=submission.summary,
    )


def submission_failed(session: Session, payload: dict, error: str) -> None:
    """Processing gave up. The case stays in the inbox, marked for manual handling."""
    submission = session.get(Submission, uuid.UUID(payload["submission_id"]))
    if submission is None or submission.status not in IN_PROGRESS:
        return
    submission.status = SubmissionStatus.FAILED
    audit.record(
        session,
        "submission.processing_failed",
        "submission",
        submission.id,
        case_id=submission.case_id,
        detail={"error": error[:500]},
    )


Handler = Callable[[Session, Storage, dict], None]
HANDLERS: dict[str, Handler] = {PROCESS_SUBMISSION: process_submission}
ON_FINAL_FAILURE: dict[str, Callable[[Session, dict, str], None]] = {
    PROCESS_SUBMISSION: submission_failed
}
