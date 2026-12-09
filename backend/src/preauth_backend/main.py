"""FastAPI entry point.  Run: uv run uvicorn preauth_backend.main:app --reload"""

from contextlib import asynccontextmanager

from fastapi import FastAPI

from . import __version__, observability
from .api import cases, policies, system
from .auth import DEV_ENVIRONMENTS, check_auth_settings
from .config import get_settings


@asynccontextmanager
async def lifespan(_: FastAPI):
    settings = get_settings()
    check_auth_settings(settings)
    observability.setup_logging(settings)
    observability.setup_error_tracking(settings)
    yield


# The interactive API pages are a development aid; they are not served when deployed.
_local = get_settings().environment in DEV_ENVIRONMENTS
app = FastAPI(
    title="PreAuth Copilot API",
    version=__version__,
    summary="Cashless pre-authorisation assistant for health insurers and TPAs",
    lifespan=lifespan,
    docs_url="/docs" if _local else None,
    redoc_url=None,
    openapi_url="/openapi.json" if _local else None,
)
observability.install(app)
app.include_router(cases.router)
app.include_router(policies.router)
app.include_router(system.router)


@app.get("/health", tags=["system"])
def health() -> dict[str, str]:
    return {"status": "ok", "version": __version__}
