"""FastAPI entry point.  Run: uv run uvicorn preauth_backend.main:app --reload"""

from fastapi import FastAPI

from . import __version__
from .config import get_settings

app = FastAPI(
    title="PreAuth Copilot API",
    version=__version__,
    summary="Cashless pre-authorisation assistant for health insurers and TPAs",
)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__, "environment": get_settings().environment}
