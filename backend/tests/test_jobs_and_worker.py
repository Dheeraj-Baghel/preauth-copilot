import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from preauth_backend import jobs, pipeline
from preauth_backend.models import AuditEvent, Job, JobStatus, Submission, SubmissionStatus, utcnow
from preauth_backend.worker import run_once
from tests.conftest import OFFICER


def the_job(session_factory) -> Job:
    with session_factory() as session:
        (job,) = session.scalars(select(Job)).all()
        return job


def test_worker_processes_a_submission(client, session_factory, storage, new_case):
    case = new_case()

    assert run_once(session_factory, storage, "test-worker") is True
    assert run_once(session_factory, storage, "test-worker") is False  # queue is empty

    submission = client.get(f"/cases/{case['id']}", headers=OFFICER).json()["submissions"][0]
    assert submission["status"] == "READY_FOR_REVIEW"
    assert submission["processed_at"] is not None
    assert all(d["page_count"] == 1 for d in submission["documents"])
    assert submission["summary"] == {
        "steps": ["inspect_documents"],
        "pages": len(submission["documents"]),
        "unreadable_documents": [],
        "progress": {"pages_total": 0, "pages": [], "reading": None},  # reading is off
    }
    job = the_job(session_factory)
    assert job.status is JobStatus.DONE and job.attempts == 1 and job.locked_by is None


def test_damaged_pdf_is_reported_not_fatal(client, session_factory, storage):
    files = [("files", ("broken.pdf", b"%PDF-1.7\nnot really a pdf", "application/pdf"))]
    case = client.post("/cases", files=files, headers=OFFICER).json()

    run_once(session_factory, storage, "w")

    submission = client.get(f"/cases/{case['id']}", headers=OFFICER).json()["submissions"][0]
    assert submission["status"] == "READY_FOR_REVIEW"
    assert submission["summary"]["unreadable_documents"] == ["broken.pdf"]
    assert submission["documents"][0]["page_count"] is None


def test_worker_leaves_a_decided_submission_alone(client, session_factory, storage, new_case):
    case = new_case()
    submission_id = case["submissions"][0]["id"]
    body = {"action": "APPROVE", "approved_amount_inr": "100"}
    assert (
        client.post(
            f"/submissions/{submission_id}/decision", json=body, headers=OFFICER
        ).status_code
        == 201
    )

    run_once(session_factory, storage, "w")

    submission = client.get(f"/cases/{case['id']}", headers=OFFICER).json()["submissions"][0]
    assert submission["status"] == "APPROVED"


def test_failed_job_is_retried_later_then_marks_the_submission_failed(
    client, session_factory, storage, new_case, monkeypatch
):
    case = new_case()

    def boom(session, storage, payload):
        raise RuntimeError("reader unavailable")

    monkeypatch.setitem(pipeline.HANDLERS, pipeline.PROCESS_SUBMISSION, boom)

    with session_factory() as session:
        for attempt in (1, 2, 3):
            job = jobs.claim(session, "w", now=utcnow() + timedelta(hours=attempt))
            assert job is not None and job.attempts == attempt
            final = jobs.fail(session, job, "RuntimeError: reader unavailable", now=utcnow())
            assert final is (attempt == 3)
            if not final:
                delay = job.run_after - utcnow()
                expected = timedelta(seconds=30 * 2 ** (attempt - 1))
                assert abs(delay - expected) < timedelta(seconds=5)
                assert jobs.claim(session, "w") is None  # not due yet
    assert the_job(session_factory).status is JobStatus.FAILED

    # The same path through the worker: one attempt allowed, handler raises.
    second = new_case()
    with session_factory() as session:
        job = session.scalars(select(Job).where(Job.status == JobStatus.QUEUED)).one()
        job.max_attempts = 1
        session.commit()
    assert run_once(session_factory, storage, "w") is True

    with session_factory() as session:
        submission = session.get(Submission, uuid.UUID(second["submissions"][0]["id"]))
        assert submission.status is SubmissionStatus.FAILED
        untouched = session.get(Submission, uuid.UUID(case["submissions"][0]["id"]))
        assert untouched.status is SubmissionStatus.RECEIVED
        actions = session.scalars(
            select(AuditEvent.action).where(AuditEvent.case_id == uuid.UUID(second["id"]))
        ).all()
    assert "submission.processing_failed" in actions

    # A person can still decide a submission whose processing failed.
    body = {"action": "APPROVE", "approved_amount_inr": "100"}
    submission_id = second["submissions"][0]["id"]
    assert (
        client.post(
            f"/submissions/{submission_id}/decision", json=body, headers=OFFICER
        ).status_code
        == 201
    )


def test_jobs_are_claimed_oldest_first_and_only_once(session_factory):
    with session_factory() as session:
        first = jobs.enqueue(session, "k", {"n": 1})
        session.commit()
        second = jobs.enqueue(session, "k", {"n": 2})
        session.commit()
        later = utcnow() + timedelta(seconds=1)

        assert jobs.claim(session, "a", now=later).id == first.id
        assert jobs.claim(session, "b", now=later).id == second.id
        assert jobs.claim(session, "c", now=later) is None


def test_stale_running_jobs_are_put_back(session_factory):
    with session_factory() as session:
        job = jobs.enqueue(session, "k", {})
        session.commit()
        claimed_at = utcnow() + timedelta(seconds=1)
        jobs.claim(session, "dead-worker", now=claimed_at)

        assert (
            jobs.requeue_stale(
                session, timedelta(minutes=10), now=claimed_at + timedelta(minutes=5)
            )
            == 0
        )
        assert (
            jobs.requeue_stale(
                session, timedelta(minutes=10), now=claimed_at + timedelta(minutes=11)
            )
            == 1
        )
        session.refresh(job)
        assert job.status is JobStatus.QUEUED and job.locked_by is None


def test_unknown_job_kind_fails_cleanly(session_factory, storage):
    with session_factory() as session:
        jobs.enqueue(session, "no_such_kind", {}, max_attempts=1)
        session.commit()
    assert run_once(session_factory, storage, "w") is True
    job = the_job(session_factory)
    assert job.status is JobStatus.FAILED and "KeyError" in job.last_error


@pytest.mark.parametrize("paise,inr", [(0, "0.00"), (1, "0.01"), (11500050, "115000.50")])
def test_money_is_exact(paise, inr):
    from decimal import Decimal

    from preauth_backend.models import inr_to_paise, paise_to_inr

    assert str(paise_to_inr(paise)) == inr
    assert inr_to_paise(Decimal(inr)) == paise
    with pytest.raises(ValueError):
        inr_to_paise(Decimal("1.005"))
