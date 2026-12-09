"""Logs, request ids, response headers and optional error tracking.

Nothing here records request bodies, document text or names: log lines carry the
method, the path (ids only), the status and the time taken.
"""

import json
import logging
import re
import uuid
from datetime import UTC, datetime
from time import perf_counter

from fastapi import FastAPI, Request

from .config import Settings

log = logging.getLogger("preauth.request")
SAFE_ID = re.compile(r"[A-Za-z0-9._-]{8,64}")
SECURITY_HEADERS = {
    "X-Content-Type-Options": "nosniff",
    "X-Frame-Options": "DENY",
    "Referrer-Policy": "no-referrer",
    "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
    "Cross-Origin-Resource-Policy": "same-site",
}
# The API serves data and files, never pages that load other resources.
API_CSP = "default-src 'none'; frame-ancestors 'none'"
DOCS_PATHS = ("/docs", "/openapi.json")
EXTRA = ("request_id", "method", "path", "status", "ms")


class JsonFormatter(logging.Formatter):
    """One JSON object per line, for a log collector."""

    def format(self, record: logging.LogRecord) -> str:
        line = {
            "at": datetime.fromtimestamp(record.created, UTC).isoformat(timespec="milliseconds"),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        line.update({k: getattr(record, k) for k in EXTRA if hasattr(record, k)})
        if record.exc_info:
            line["error"] = record.exc_info[0].__name__
        return json.dumps(line)


def setup_logging(settings: Settings) -> None:
    handler = logging.StreamHandler()
    if settings.log_json:
        handler.setFormatter(JsonFormatter())
    else:
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
    root = logging.getLogger()
    root.handlers[:] = [handler]
    root.setLevel(logging.INFO)


def setup_error_tracking(settings: Settings) -> bool:
    """Send unhandled errors to Sentry when a DSN is set. No personal data, request
    bodies or local variables leave the process."""
    if not settings.sentry_dsn:
        return False
    import sentry_sdk

    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        environment=settings.environment,
        send_default_pii=False,
        max_request_body_size="never",
        include_local_variables=False,
        traces_sample_rate=0.0,
    )
    return True


def install(app: FastAPI) -> None:
    @app.middleware("http")
    async def request_log_and_headers(request: Request, call_next):
        supplied = request.headers.get("x-request-id", "")
        request_id = supplied if SAFE_ID.fullmatch(supplied) else uuid.uuid4().hex
        started = perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
        finally:
            log.info(
                "%s %s %s",
                request.method,
                request.url.path,
                status,
                extra={
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,  # ids only; the query string is left out
                    "status": status,
                    "ms": round((perf_counter() - started) * 1000, 1),
                },
            )
        response.headers["X-Request-ID"] = request_id
        for name, value in SECURITY_HEADERS.items():
            response.headers.setdefault(name, value)
        if not request.url.path.startswith(DOCS_PATHS):
            response.headers.setdefault("Content-Security-Policy", API_CSP)
            response.headers.setdefault("Cache-Control", "no-store")
        return response
