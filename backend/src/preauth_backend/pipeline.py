"""What the worker does with each kind of job.

Optional synthetic document reading follows inspection. Adjudication is a later phase.
"""

import io
import uuid
from collections.abc import Callable
from datetime import timedelta
from time import monotonic

from pypdf import PdfReader
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from . import audit, checks, extraction, reading
from .config import get_settings
from .models import Case, Document, ModelCall, Submission, SubmissionStatus, utcnow
from .reference import get_reference
from .storage import Storage

PROCESS_SUBMISSION = "process_submission"
RECHECK_SUBMISSION = "recheck_submission"
# Shown on the case screen, but too bulky (and, for the reply, too wordy) for the audit trail.
AUDIT_OMITS = {"progress", "draft_reply", "reading"}
FINAL = (SubmissionStatus.APPROVED, SubmissionStatus.REFERRED)
IN_PROGRESS = (SubmissionStatus.RECEIVED, SubmissionStatus.PROCESSING)


def count_pages(document: Document, data: bytes) -> int | None:
    if document.content_type != "application/pdf":
        return 1
    try:
        return len(PdfReader(io.BytesIO(data), strict=False).pages)
    except Exception:
        return None  # damaged PDF: reported to the reviewer, not a reason to stop


def process_submission(session: Session, storage: Storage, payload: dict) -> None:
    submission = session.get(Submission, uuid.UUID(payload["submission_id"]), with_for_update=True)
    if submission is None or submission.status not in IN_PROGRESS or submission.case.closed_at:
        return  # deleted, or a person already decided while this was queued
    submission.status = SubmissionStatus.PROCESSING
    documents = list(submission.documents)
    session.commit()

    settings = get_settings()
    vision = settings.synthetic_vision_enabled
    sections = get_reference(settings.reference_dir).bill_sections if vision else None
    unreadable = []
    pages = 0
    counts = {}
    contents = {}
    for document in documents:
        contents[document.id] = data = storage.read(document.storage_key)
        count = counts[document.id] = count_pages(document, data)
        if count is None or count == 0:
            unreadable.append(document.filename)
        else:
            pages += count

    results = []
    blocked = None
    started = monotonic()
    allowance = None  # pages that may still be sent to the hosted model today
    if vision and settings.max_model_pages_per_day:
        used = session.scalar(
            select(func.count())
            .select_from(ModelCall)
            .where(ModelCall.outcome == "ok", ModelCall.at > utcnow() - timedelta(hours=24))
        )
        allowance = max(0, settings.max_model_pages_per_day - used)
        session.rollback()
    saved_only = settings.model_copy(update={"vision_saved_answers_only": True})
    progress = {"pages_total": pages if vision else 0, "pages": [], "reading": None}

    def show_progress() -> bool:
        """Save how far reading has got, so the case screen can follow along. Returns
        False if a person decided meanwhile, in which case reading stops."""
        session.refresh(submission, ["status"])
        case = session.get(Case, submission.case_id, populate_existing=True)
        if submission.status not in IN_PROGRESS or case.closed_at:
            session.rollback()
            return False
        submission.summary = {"progress": {**progress, "pages": list(progress["pages"])}}
        session.commit()
        return True

    for document in documents if vision else []:
        for number in range(1, (counts[document.id] or 0) + 1):
            if len(results) >= reading.MAX_PAGES or monotonic() - started > 240:
                break
            progress["reading"] = {"filename": document.filename, "page": number}
            if not show_progress():
                return
            page_started = monotonic()
            over_limit = allowance is not None and allowance <= 0
            result = extraction.read_page(
                document,
                contents[document.id],
                number,
                saved_only if over_limit else settings,
                blocked,
                sections,
            )
            if over_limit and "no_saved_answer" in result.issues:
                result.issues[result.issues.index("no_saved_answer")] = "daily_model_limit"
            if allowance is not None:
                allowance -= sum(call.outcome == "ok" for call in result.calls)
            results.append(result)
            progress["pages"].append(
                {
                    **result.metadata(),
                    "filename": document.filename,
                    "seconds": round(monotonic() - page_started, 1),
                }
            )
            for reason in result.issues:
                if reason in {"missing_gemini_key", "invalid_gemini_model"} or reason.startswith(
                    ("gemini_http_40", "gemini_http_429")
                ):
                    blocked = reason
    progress["reading"] = None

    session.refresh(submission, ["status"], with_for_update=True)
    case = session.get(Case, submission.case_id, populate_existing=True, with_for_update=True)
    if submission.status not in IN_PROGRESS or case.closed_at:
        return
    session.refresh(submission, ["documents"])
    if {d.id for d in submission.documents} != set(counts):
        return  # newer documents already queued a fresh job
    for document in documents:
        document.page_count = counts[document.id]
    submission.summary = {
        "steps": ["inspect_documents"],
        "pages": pages,
        "unreadable_documents": unreadable,
        "progress": progress,
    }
    if vision:
        extraction.persist(session, documents, results)
        reading_summary = extraction.summarize(results, submission.stage)
        omitted = pages - len(results)
        if omitted or unreadable:
            reading_summary["bill_reconciliation"]["status"] = "unverified"
        submission.summary = {
            **submission.summary,
            "steps": ["inspect_documents", "read_documents"],
            "reading": reading_summary,
            "pages_not_attempted": omitted,
            "human_review_required": True,
        }
        checks.run(session, submission, get_reference(settings.reference_dir))
        submission.summary = {
            **submission.summary,
            "steps": ["inspect_documents", "read_documents", "run_checks"],
        }
    submission.status = SubmissionStatus.READY_FOR_REVIEW
    submission.processed_at = utcnow()
    audit.record(
        session,
        "submission.processed",
        "submission",
        submission.id,
        case_id=submission.case_id,
        detail={k: v for k, v in submission.summary.items() if k not in AUDIT_OMITS},
    )


def submission_failed(session: Session, payload: dict, error: str) -> None:
    """Processing gave up. The case stays in the inbox, marked for manual handling."""
    submission = session.get(Submission, uuid.UUID(payload["submission_id"]))
    if submission is None or submission.status not in IN_PROGRESS or submission.case.closed_at:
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


def recheck_submission(session: Session, storage: Storage, payload: dict) -> None:
    """Run the checks again on what is already read, after a person corrected a value."""
    submission = session.get(Submission, uuid.UUID(payload["submission_id"]), with_for_update=True)
    if submission is None or submission.status in (*FINAL, *IN_PROGRESS):
        return  # decided, or being read again from scratch anyway
    case = session.get(Case, submission.case_id, with_for_update=True)
    if case.closed_at:
        return
    if "reading" not in (submission.summary or {}):
        return
    checks.run(session, submission, get_reference(get_settings().reference_dir))


Handler = Callable[[Session, Storage, dict], None]
HANDLERS: dict[str, Handler] = {
    PROCESS_SUBMISSION: process_submission,
    RECHECK_SUBMISSION: recheck_submission,
}
ON_FINAL_FAILURE: dict[str, Callable[[Session, dict, str], None]] = {
    PROCESS_SUBMISSION: submission_failed
}
