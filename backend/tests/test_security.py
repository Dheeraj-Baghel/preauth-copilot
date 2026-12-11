import json
import logging
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from pydantic import SecretStr

from preauth_backend import observability, reading
from preauth_backend.auth import check_auth_settings
from preauth_backend.config import Settings
from tests.conftest import OFFICER

SECRET = "a-test-secret-that-is-long-enough-123456"


def token(email="officer@example.test", *, secret=SECRET, aud="authenticated", minutes=30, **extra):
    claims = {"email": email, "aud": aud, "exp": datetime.now(UTC) + timedelta(minutes=minutes)}
    return jwt.encode({**claims, **extra}, secret, algorithm="HS256")


def bearer(value: str) -> dict:
    return {"Authorization": f"Bearer {value}"}


@pytest.fixture
def token_mode(settings):
    settings.environment = "production"
    settings.auth_mode = "token"
    settings.auth_jwt_secret = SECRET
    return settings


def test_a_valid_token_signs_in_and_the_role_comes_from_our_records(client, token_mode):
    # The token claims to be an admin; only the users table decides the role.
    me = client.get("/me", headers=bearer(token(role="ADMIN", app_metadata={"role": "ADMIN"})))
    assert me.status_code == 200 and me.json()["role"] == "MEDICAL_OFFICER"
    assert client.get("/submissions", headers=bearer(token("desk@example.test"))).status_code == 403
    assert client.get("/me", headers=bearer(token("OFFICER@example.test"))).status_code == 200


@pytest.mark.parametrize(
    "headers",
    [
        {},
        {"Authorization": "Basic abc"},
        bearer("not-a-token"),
        bearer(token(secret="another-secret-that-is-also-long-enough-1")),
        bearer(token(minutes=-5)),
        bearer(token(aud="someone-else")),
        bearer(jwt.encode({"email": "officer@example.test", "aud": "authenticated"}, SECRET)),
        bearer(
            jwt.encode(
                {"email": "officer@example.test", "aud": "authenticated", "exp": 9999999999},
                "",
                algorithm="none",
            )
        ),
    ],
    ids=[
        "none",
        "basic",
        "garbage",
        "wrong-secret",
        "expired",
        "wrong-audience",
        "no-expiry",
        "unsigned",
    ],
)
def test_bad_tokens_are_refused(client, token_mode, headers):
    response = client.get("/me", headers=headers)
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"


def test_token_mode_ignores_the_development_header_and_unknown_people(client, token_mode):
    assert client.get("/me", headers=OFFICER).status_code == 401
    assert client.get("/me", headers=bearer(token("stranger@example.test"))).status_code == 403
    assert client.get("/dev/users").status_code == 404


def test_the_app_refuses_unsafe_sign_in_settings():
    check_auth_settings(Settings(environment="local", auth_mode="dev"))
    check_auth_settings(
        Settings(environment="production", auth_mode="token", auth_jwt_secret=SECRET)
    )
    for bad in (
        Settings(environment="production", auth_mode="dev"),
        Settings(environment="production", auth_mode="token", auth_jwt_secret="short"),
        Settings(environment="local", auth_mode="none"),
    ):
        with pytest.raises(RuntimeError):
            check_auth_settings(bad)


def test_every_response_carries_security_headers_and_a_request_id(client):
    response = client.get("/health")
    assert response.json() == {"status": "ok", "version": "0.1.0"}
    assert response.headers["x-content-type-options"] == "nosniff"
    assert response.headers["x-frame-options"] == "DENY"
    assert response.headers["content-security-policy"].startswith("default-src 'none'")
    assert response.headers["cache-control"] == "no-store"
    assert len(response.headers["x-request-id"]) == 32

    kept = client.get("/health", headers={"X-Request-ID": "trace-1234-abcd"})
    assert kept.headers["x-request-id"] == "trace-1234-abcd"
    replaced = client.get("/health", headers={"X-Request-ID": "bad id with spaces"})
    assert replaced.headers["x-request-id"] != "bad id with spaces"
    denied = client.get("/submissions", headers={"X-Dev-User": "desk@example.test"})
    assert denied.status_code == 403 and "x-request-id" in denied.headers


def test_request_log_line_has_the_path_but_not_the_query(client, caplog):
    with caplog.at_level(logging.INFO, logger="preauth.request"):
        client.get("/submissions?status=READY_FOR_REVIEW&note=secret-text", headers=OFFICER)
    (record,) = [r for r in caplog.records if r.name == "preauth.request"]
    line = json.loads(observability.JsonFormatter().format(record))
    assert line["path"] == "/submissions" and line["status"] == 200 and line["method"] == "GET"
    assert "secret-text" not in json.dumps(line)
    assert {"at", "level", "request_id", "ms"} <= set(line)


def test_saved_answers_are_reused_and_never_fetched_when_told_not_to(
    tmp_path, settings, monkeypatch
):
    settings.vision_cache_dir = tmp_path
    settings.gemini_model = "model-a"
    answer = reading.PageCandidate(doc_type="id_card", fields=[], bill_rows=[])
    asked = []

    def fake(image, mime, s):
        asked.append(s.gemini_model)
        return answer, {"promptTokenCount": 900, "candidatesTokenCount": 40}

    monkeypatch.setattr(reading, "ask_model", fake)
    calls: list[reading.ModelCall] = []
    assert reading.vision(b"img-1", "image/png", settings, b"file", 2, calls) == answer
    # Same file and page, rendered differently: the saved answer is found, nothing is asked.
    assert reading.vision(b"img-2", "image/png", settings, b"file", 2, calls) == answer
    assert asked == ["model-a"]
    assert [(c.outcome, c.prompt_tokens, c.output_tokens) for c in calls] == [
        ("ok", 900, 40),
        ("saved_answer", None, None),
    ]

    settings.vision_saved_answers_only = True
    with pytest.raises(reading.ReadError, match="^no_saved_answer$"):
        reading.vision(b"img", "image/png", settings, b"file", 3, calls)
    assert asked == ["model-a"]


def test_a_busy_model_is_retried_then_the_fallback_is_used_and_all_attempts_are_logged(
    settings, monkeypatch
):
    settings.gemini_model, settings.gemini_fallback_model = "first", "second"
    answer = reading.PageCandidate(doc_type="other", fields=[], bill_rows=[])

    def fake(image, mime, s):
        if s.gemini_model == "first":
            raise reading.ReadError("gemini_http_503")
        return answer, {}

    monkeypatch.setattr(reading, "ask_model", fake)
    monkeypatch.setattr(reading, "sleep", lambda _: None)
    calls: list[reading.ModelCall] = []
    assert reading.vision(b"img", "image/png", settings, calls=calls) == answer
    assert [(c.model, c.outcome) for c in calls] == [
        ("first", "gemini_http_503"),
        ("first", "gemini_http_503"),
        ("second", "ok"),
    ]

    def refused(image, mime, s):
        raise reading.ReadError("gemini_http_429")

    monkeypatch.setattr(reading, "ask_model", refused)
    calls.clear()
    with pytest.raises(reading.ReadError, match="gemini_http_429"):
        reading.vision(b"img", "image/png", settings, calls=calls)
    assert len(calls) == 1  # a quota refusal is not retried


def test_nobody_is_signed_in_by_default_even_locally(client, new_case):
    case = new_case()
    for path in ("/me", "/submissions", "/metrics", f"/cases/{case['id']}", "/policies"):
        assert client.get(path, headers={"X-Dev-User": ""}).status_code == 401, path
    assert client.get("/health", headers={"X-Dev-User": ""}).status_code == 200


def test_daily_limit_on_live_reading_spares_saved_answers(
    client, settings, session_factory, storage, new_case, monkeypatch, tmp_path
):
    from preauth_backend.worker import run_once
    from tests.test_reading import candidate, ocr

    settings.synthetic_vision_enabled = True
    settings.max_model_pages_per_day = 2
    settings.vision_cache_dir = tmp_path / "answers"
    monkeypatch.setattr(reading, "render", lambda *_: (b"demo", "image/png"))
    monkeypatch.setattr(reading, "ocr_page", lambda *_: ocr("Grand Total 300.00"))
    asked = []

    def fake(image, mime, s):
        asked.append(1)
        return candidate(), {}

    monkeypatch.setattr(reading, "ask_model", fake)
    first = new_case()
    pages = len(first["submissions"][0]["documents"])
    assert pages > 2
    assert run_once(session_factory, storage, "w")
    read = client.get(f"/cases/{first['id']}").json()["submissions"][0]["summary"]["progress"][
        "pages"
    ]
    assert len(asked) == 2  # the limit
    assert [p["model"] for p in read] == ["ok", "ok"] + [None] * (pages - 2)
    assert all(p["issues"] == ["daily_model_limit"] for p in read[2:])

    # The same documents again: the two saved answers are reused, nothing new is asked.
    second = new_case()
    assert run_once(session_factory, storage, "w")
    again = client.get(f"/cases/{second['id']}").json()["submissions"][0]["summary"]["progress"][
        "pages"
    ]
    assert len(asked) == 2
    assert [p["model"] for p in again[:2]] == ["saved_answer", "saved_answer"]
    assert client.get("/metrics").json()["model_calls"] == 2


def test_demo_sign_in_issues_a_real_token_only_where_switched_on(client, token_mode):
    no_user = {"X-Dev-User": ""}
    supervisor = {"email": "supervisor@example.test", "password": "fixture-supervisor"}
    desk = {"email": "desk@example.test", "password": "fixture-hospital-desk"}
    assert client.get("/auth/options").json() == {"mode": "token"}
    assert client.post("/auth/demo", json=supervisor, headers=no_user).status_code == 404

    token_mode.demo_sign_in = True
    token_mode.demo_supervisor_password = SecretStr(supervisor["password"])
    token_mode.demo_desk_password = SecretStr(desk["password"])
    assert client.get("/auth/options").json() == {"mode": "demo"}
    session = client.post("/auth/demo", json=supervisor, headers=no_user).json()
    assert session["user"]["role"] == "SUPERVISOR"
    assert client.get("/me", headers=bearer(session["token"])).json()["role"] == "SUPERVISOR"
    assert client.get("/submissions", headers=bearer(session["token"])).status_code == 200

    desk_session = client.post("/auth/demo", json={**desk, "role": "ADMIN"}).json()
    assert desk_session["user"]["role"] == "HOSPITAL_DESK"
    assert client.get("/submissions", headers=bearer(desk_session["token"])).status_code == 403
    assert client.post("/auth/demo", json={"role": "SUPERVISOR"}).status_code == 422
    assert client.get("/me", headers=bearer(token())).status_code == 401  # old role-only token
    assert client.get("/dev/users").status_code == 404
    for body in (
        {**supervisor, "password": desk["password"]},
        {**supervisor, "email": "unknown@example.test"},
        {**supervisor, "email": "admin@example.test"},
    ):
        refused = client.post("/auth/demo", json=body)
        assert (refused.status_code, refused.json()) == (
            401,
            {"detail": "Incorrect email or password"},
        )

    claims = jwt.decode(session["token"], SECRET, algorithms=["HS256"], audience="authenticated")
    lifetime = datetime.fromtimestamp(claims["exp"], UTC) - datetime.now(UTC)
    assert timedelta(hours=7) < lifetime <= timedelta(hours=8)


def test_demo_sign_in_is_off_in_development_mode_and_needs_token_mode(client):
    assert client.get("/auth/options").json() == {"mode": "dev"}
    assert (
        client.post(
            "/auth/demo", json={"email": "admin@example.test", "password": "test"}
        ).status_code
        == 404
    )
    with pytest.raises(RuntimeError):
        check_auth_settings(Settings(environment="local", auth_mode="dev", demo_sign_in=True))


def test_files_can_be_kept_in_the_database(session_factory):
    from preauth_backend.storage import DatabaseStorage

    storage = DatabaseStorage(session_factory)
    storage.save("case/submission/file.pdf", b"%PDF-1.7 first")
    storage.save("case/submission/file.pdf", b"%PDF-1.7 second")  # same key: replaced
    assert storage.read("case/submission/file.pdf") == b"%PDF-1.7 second"
    with pytest.raises(FileNotFoundError):
        storage.read("missing")


def test_the_whole_upload_and_read_path_works_with_files_in_the_database(
    client, session_factory, new_case
):
    from preauth_backend.main import app
    from preauth_backend.storage import DatabaseStorage, get_storage
    from preauth_backend.worker import run_once

    storage = DatabaseStorage(session_factory)
    app.dependency_overrides[get_storage] = lambda: storage
    case = new_case()
    document = case["submissions"][0]["documents"][0]
    more = client.post(
        f"/cases/{case['id']}/submissions",
        files=[("files", ("bill.pdf", b"%PDF-1.7 not a real bill", "application/pdf"))],
        data={"stage": "DISCHARGE"},
    )
    assert more.status_code == 201
    assert run_once(session_factory, storage, "w") and run_once(session_factory, storage, "w")

    page = client.get(f"/documents/{document['id']}/pages/1")
    assert page.status_code == 200 and page.content.startswith(b"\x89PNG")
    events = [e["action"] for e in client.get(f"/cases/{case['id']}/audit").json()]
    assert events[:2] == ["case.created", "submission.received"]
