"""FastAPI entry point.  Run: uv run uvicorn preauth_backend.main:app --reload"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import __version__
from .api import cases, policies, system
from .auth import DEV_ENVIRONMENTS
from .config import get_settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    if settings.auth_mode == "dev" and settings.environment not in DEV_ENVIRONMENTS:
        raise RuntimeError("Development sign-in (AUTH_MODE=dev) is only allowed locally")
    yield


app = FastAPI(
    title="PreAuth Copilot API",
    version=__version__,
    summary="Cashless pre-authorisation assistant for health insurers and TPAs",
    lifespan=lifespan,
)
app.include_router(cases.router)
app.include_router(policies.router)
app.include_router(system.router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__, "environment": get_settings().environment}
