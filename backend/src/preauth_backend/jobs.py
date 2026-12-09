"""A small job queue kept in the database.

A job is a row. A worker claims the oldest due row, runs it, and marks it done. A failed job
is retried later with a growing delay, then marked failed. On Postgres the claim uses
FOR UPDATE SKIP LOCKED so several workers never take the same job; SQLite ignores that
clause, which is fine for the single local worker.
"""

from datetime import datetime, timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from .models import Job, JobStatus, utcnow

RETRY_BASE_SECONDS = 30


def enqueue(session: Session, kind: str, payload: dict, *, max_attempts: int = 3) -> Job:
    job = Job(kind=kind, payload=payload, max_attempts=max_attempts)
    session.add(job)
    return job


def claim(session: Session, worker_id: str, now: datetime | None = None) -> Job | None:
    now = now or utcnow()
    job = session.scalars(
        select(Job)
        .where(Job.status == JobStatus.QUEUED, Job.run_after <= now)
        .order_by(Job.run_after, Job.created_at)
        .limit(1)
        .with_for_update(skip_locked=True)
    ).first()
    if job is None:
        session.rollback()
        return None
    job.status = JobStatus.RUNNING
    job.attempts += 1
    job.locked_at = now
    job.locked_by = worker_id
    session.commit()
    return job


def complete(session: Session, job: Job, now: datetime | None = None) -> None:
    job.status = JobStatus.DONE
    job.finished_at = now or utcnow()
    job.locked_at = job.locked_by = None
    session.commit()


def fail(session: Session, job: Job, error: str, now: datetime | None = None) -> bool:
    """Record a failure. Returns True when the job has no attempts left."""
    now = now or utcnow()
    job.last_error = error[:2000]
    job.locked_at = job.locked_by = None
    final = job.attempts >= job.max_attempts
    if final:
        job.status = JobStatus.FAILED
        job.finished_at = now
    else:
        job.status = JobStatus.QUEUED
        job.run_after = now + timedelta(seconds=RETRY_BASE_SECONDS * 2 ** (job.attempts - 1))
    session.commit()
    return final


def requeue_stale(session: Session, older_than: timedelta, now: datetime | None = None) -> int:
    """Put back jobs whose worker died mid-run (still RUNNING long after being claimed)."""
    now = now or utcnow()
    stale = session.scalars(
        select(Job).where(Job.status == JobStatus.RUNNING, Job.locked_at < now - older_than)
    ).all()
    for job in stale:
        job.status = JobStatus.QUEUED
        job.run_after = now
        job.locked_at = job.locked_by = None
        job.last_error = "worker stopped before finishing"
    session.commit()
    return len(stale)
