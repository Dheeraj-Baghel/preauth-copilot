"""Test setup. Uses a throwaway SQLite file, or TEST_DATABASE_URL (Postgres in CI)."""

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from preauth_backend import pipeline
from preauth_backend.config import REPO_ROOT, Settings, get_settings
from preauth_backend.db import get_session, make_engine, make_session_factory
from preauth_backend.main import app
from preauth_backend.models import Base
from preauth_backend.seed import seed_members, seed_policies, seed_users
from preauth_backend.storage import LocalStorage, get_storage

SAMPLE = REPO_ROOT / "data" / "samples" / "PA-001"
OFFICER = {"X-Dev-User": "officer@example.test"}
SUPERVISOR = {"X-Dev-User": "supervisor@example.test"}
ADMIN = {"X-Dev-User": "admin@example.test"}
DESK = {"X-Dev-User": "desk@example.test"}


def sample_files(stage: str = "pre_auth", limit: int | None = None):
    paths = sorted((SAMPLE / stage).glob("*.pdf"))[:limit]
    return [("files", (p.name, p.read_bytes(), "application/pdf")) for p in paths]


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        environment="test",
        auth_mode="dev",
        synthetic_vision_enabled=False,
        gemini_api_key="",
        storage_dir=tmp_path / "storage",
        database_url=os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path}/test.db",
    )


@pytest.fixture
def session_factory(settings: Settings, monkeypatch):
    monkeypatch.setattr(pipeline, "get_settings", lambda: settings)
    engine = make_engine(settings.database_url)
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    factory = make_session_factory(engine)
    with factory() as session:
        seed_users(session)
        seed_policies(session, settings.reference_dir)
        seed_members(session, settings.reference_dir)
        session.commit()
    yield factory
    Base.metadata.drop_all(engine)
    engine.dispose()


@pytest.fixture
def storage(settings: Settings) -> LocalStorage:
    return LocalStorage(settings.storage_dir)


@pytest.fixture
def client(settings, session_factory, storage):
    def session_override():
        with session_factory() as session:
            try:
                yield session
                session.commit()
            except Exception:
                session.rollback()
                raise

    app.dependency_overrides[get_session] = session_override
    app.dependency_overrides[get_settings] = lambda: settings
    app.dependency_overrides[get_storage] = lambda: storage
    # Requests are made as the medical officer unless a test names someone else.
    with TestClient(app, headers=OFFICER) as test_client:
        yield test_client
    app.dependency_overrides.clear()


@pytest.fixture
def new_case(client):
    def create(**form):
        response = client.post("/cases", files=sample_files(), data=form, headers=DESK)
        assert response.status_code == 201, response.text
        return response.json()

    return create
