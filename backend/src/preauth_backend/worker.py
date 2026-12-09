"""Background worker: takes jobs from the queue table and runs them.

Run: uv run python -m preauth_backend.cli worker
"""

import logging
import os
import signal
import socket
import time
from datetime import timedelta

from sqlalchemy.orm import Session, sessionmaker

from . import jobs
from .config import get_settings
from .db import get_session_factory
from .pipeline import HANDLERS, ON_FINAL_FAILURE
from .storage import Storage, get_storage

log = logging.getLogger("preauth.worker")


def run_once(session_factory: sessionmaker[Session], storage: Storage, worker_id: str) -> bool:
    """Run one due job. Returns False when the queue has nothing due."""
    with session_factory() as session:
        job = jobs.claim(session, worker_id)
        if job is None:
            return False
        kind, payload = job.kind, dict(job.payload)
        try:
            HANDLERS[kind](session, storage, payload)
            jobs.complete(session, job)
            log.info("job done kind=%s id=%s", kind, job.id)
        except Exception as exc:
            session.rollback()
            error = f"{type(exc).__name__}: {exc}"
            final = jobs.fail(session, job, error)
            log.warning("job failed kind=%s id=%s final=%s error=%s", kind, job.id, final, error)
            if final and kind in ON_FINAL_FAILURE:
                ON_FINAL_FAILURE[kind](session, payload, error)
                session.commit()
        return True


def run_forever(poll_seconds: float = 1.0) -> None:
    settings = get_settings()
    session_factory = get_session_factory()
    storage = get_storage()
    worker_id = f"{socket.gethostname()}:{os.getpid()}"
    stale_after = timedelta(minutes=settings.job_stale_after_minutes)
    stopping = False

    def stop(*_):
        nonlocal stopping
        stopping = True

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    log.info("worker %s started", worker_id)
    last_sweep = 0.0
    while not stopping:
        if time.monotonic() - last_sweep > 60:
            with session_factory() as session:
                requeued = jobs.requeue_stale(session, stale_after)
            if requeued:
                log.warning("requeued %s stale jobs", requeued)
            last_sweep = time.monotonic()
        if not run_once(session_factory, storage, worker_id):
            time.sleep(poll_seconds)
    log.info("worker %s stopped", worker_id)
