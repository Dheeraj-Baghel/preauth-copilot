import hashlib
from datetime import datetime, timedelta

from sqlalchemy import select

from preauth_backend import reading
from preauth_backend.models import AuditEvent, Job, JobStatus
from preauth_backend.worker import run_once
from tests.conftest import ADMIN, DESK, OFFICER, SAMPLE, sample_files


def parse(value: str) -> datetime:
    return datetime.fromisoformat(value)


def test_upload_opens_a_case_starts_the_clock_and_queues_a_job(client, session_factory, new_case):
    case = new_case(policy_id="FIC-CORE", patient_name="Test Patient", hospital_id="H01")

    assert case["ref"].startswith("C-")
    (submission,) = case["submissions"]
    assert submission["stage"] == "PRE_AUTH"
    assert submission["status"] == "RECEIVED"
    assert parse(submission["deadline_at"]) - parse(submission["received_at"]) == timedelta(hours=1)

    originals = {p.name: p.read_bytes() for p in (SAMPLE / "pre_auth").glob("*.pdf")}
    assert {d["filename"] for d in submission["documents"]} == set(originals)
    for document in submission["documents"]:
        data = originals[document["filename"]]
        assert document["sha256"] == hashlib.sha256(data).hexdigest()
        assert document["content_type"] == "application/pdf"

    with session_factory() as session:
        (job,) = session.scalars(select(Job)).all()
    assert job.status is JobStatus.QUEUED
    assert job.payload == {"submission_id": submission["id"]}


def test_discharge_submission_gets_a_three_hour_deadline(client, new_case):
    case = new_case()
    response = client.post(
        f"/cases/{case['id']}/submissions",
        files=sample_files("discharge"),
        data={"stage": "DISCHARGE"},
        headers=DESK,
    )
    assert response.status_code == 201, response.text
    body = response.json()
    assert parse(body["deadline_at"]) - parse(body["received_at"]) == timedelta(hours=3)

    case = client.get(f"/cases/{case['id']}", headers=OFFICER).json()
    assert [s["stage"] for s in case["submissions"]] == ["PRE_AUTH", "DISCHARGE"]


def test_stored_document_can_be_downloaded_unchanged(client, new_case):
    document = new_case()["submissions"][0]["documents"][0]
    response = client.get(f"/documents/{document['id']}/file", headers=OFFICER)
    assert response.status_code == 200
    assert hashlib.sha256(response.content).hexdigest() == document["sha256"]
    assert response.headers["x-content-type-options"] == "nosniff"


def test_file_type_is_judged_by_content_not_name(client):
    files = [("files", ("bill.pdf", b"this is not a pdf", "application/pdf"))]
    response = client.post("/cases", files=files, headers=DESK)
    assert response.status_code == 415


def test_oversized_and_too_many_files_are_refused(client, settings):
    settings.max_upload_mb = 1
    big = b"%PDF-1.7\n" + b"0" * (1024 * 1024 + 1)
    response = client.post(
        "/cases", files=[("files", ("big.pdf", big, "application/pdf"))], headers=DESK
    )
    assert response.status_code == 413

    settings.max_files_per_upload = 2
    response = client.post("/cases", files=sample_files(limit=3), headers=DESK)
    assert response.status_code == 413


def test_unsafe_filenames_are_cleaned(client):
    data = (SAMPLE / "pre_auth" / "cashless_request.pdf").read_bytes()
    files = [("files", ("..\\..\\etc/pa$$wd<1>.pdf", data, "application/pdf"))]
    response = client.post("/cases", files=files, headers=DESK)
    assert response.status_code == 201
    assert response.json()["submissions"][0]["documents"][0]["filename"] == "pa__wd_1_.pdf"


def test_unknown_policy_is_refused(client):
    response = client.post(
        "/cases", files=sample_files(limit=1), data={"policy_id": "NOPE"}, headers=DESK
    )
    assert response.status_code == 422


def test_inbox_is_ordered_by_deadline_and_filters(client, new_case):
    first = new_case(patient_name="First")
    second = new_case(patient_name="Second")
    client.post(
        f"/cases/{first['id']}/submissions",
        files=sample_files("discharge"),
        data={"stage": "DISCHARGE"},
        headers=DESK,
    )

    inbox = client.get("/submissions", headers=OFFICER).json()
    assert inbox["total"] == 3
    deadlines = [parse(i["deadline_at"]) for i in inbox["items"]]
    assert deadlines == sorted(deadlines)
    assert [i["patient_name"] for i in inbox["items"]] == ["First", "Second", "First"]
    assert all(0 < i["seconds_to_deadline"] <= 3 * 3600 for i in inbox["items"])
    assert inbox["items"][0]["document_count"] == len(first["submissions"][0]["documents"])

    only_discharge = client.get("/submissions?stage=DISCHARGE", headers=OFFICER).json()
    assert only_discharge["total"] == 1
    none_ready = client.get("/submissions?status=READY_FOR_REVIEW", headers=OFFICER).json()
    assert none_ready["total"] == 0
    page = client.get("/submissions?limit=1&offset=1", headers=OFFICER).json()
    assert page["total"] == 3 and [i["case_id"] for i in page["items"]] == [second["id"]]


def test_roles(client, new_case):
    case = new_case()
    submission_id = case["submissions"][0]["id"]
    approve = {"action": "APPROVE", "approved_amount_inr": "1000.00"}

    assert client.get("/submissions", headers=DESK).status_code == 403
    assert client.get(f"/cases/{case['id']}", headers=DESK).status_code == 403
    assert (
        client.post(
            f"/submissions/{submission_id}/decision", json=approve, headers=DESK
        ).status_code
        == 403
    )
    assert (
        client.post(
            f"/submissions/{submission_id}/decision", json=approve, headers=ADMIN
        ).status_code
        == 403
    )
    assert (
        client.get("/submissions", headers={"X-Dev-User": "nobody@example.test"}).status_code == 403
    )


def test_dev_sign_in_is_refused_outside_local_and_test(client, settings):
    settings.environment = "production"
    assert client.get("/submissions", headers=OFFICER).status_code == 401


def test_close_and_remove_case_keep_audit_and_block_changes(client, new_case, session_factory):
    case = new_case()
    path = f"/cases/{case['id']}"
    submission_id = case["submissions"][0]["id"]
    document_id = case["submissions"][0]["documents"][0]["id"]
    assert client.post(path + "/close", headers=DESK).status_code == 403
    assert client.delete(path, headers=ADMIN).status_code == 403
    assert client.post(path + "/close").json()["closed_at"]
    assert client.get(path).status_code == 200
    assert client.get("/submissions").json()["items"][0]["case_closed_at"]
    assert client.get("/metrics").json()["open"] == 0
    assert (
        client.post(
            path + "/submissions", files=sample_files("discharge"), data={"stage": "DISCHARGE"}
        ).status_code
        == 409
    )
    assert (
        client.post(
            f"/submissions/{submission_id}/decision",
            json={"action": "APPROVE", "approved_amount_inr": "1000"},
        ).status_code
        == 409
    )
    assert client.delete(path).status_code == 204
    assert client.get(path).status_code == 404
    assert client.get(path + "/audit").status_code == 404
    assert client.get(f"/documents/{document_id}/pages/1").status_code == 404
    assert client.get(f"/documents/{document_id}/file").status_code == 404
    assert client.get("/submissions").json()["total"] == 0
    with session_factory() as session:
        assert "case.closed" in session.scalars(select(AuditEvent.action)).all()
        assert "case.removed" in session.scalars(select(AuditEvent.action)).all()


def test_rejects_named_packets_uploaded_to_the_other_stage(client, new_case):
    res = client.post("/cases", files=sample_files("discharge"))
    assert res.status_code == 422
    assert "Wrong documents for Pre-authorisation" in res.json()["detail"]
    case = new_case()
    res = client.post(
        f"/cases/{case['id']}/submissions", files=sample_files(), data={"stage": "DISCHARGE"}
    )
    assert res.status_code == 422
    assert "Wrong documents for Discharge" in res.json()["detail"]
    assert client.get("/submissions").json()["total"] == 1


def test_renamed_cached_discharge_page_is_still_wrong_for_pre_auth(
    client, settings, session_factory, storage, tmp_path, monkeypatch
):
    data = (SAMPLE / "discharge" / "discharge_summary.pdf").read_bytes()
    settings.synthetic_vision_enabled = True
    settings.vision_saved_answers_only = True
    settings.vision_cache_dir = tmp_path
    key = reading.answer_key(data, 1, settings.gemini_model)
    candidate = reading.PageCandidate(doc_type="discharge_summary", fields=[], bill_rows=[])
    (tmp_path / f"{key}.json").write_text(candidate.model_dump_json())
    monkeypatch.setattr(reading, "render", lambda *_: (b"image", "image/png"))
    monkeypatch.setattr(reading, "ocr_page", lambda _: reading.OCR(10, 10, []))
    response = client.post("/cases", files=[("files", ("scan.pdf", data, "application/pdf"))])
    assert response.status_code == 201
    assert run_once(session_factory, storage, "test-worker")
    sub = client.get(f"/cases/{response.json()['id']}").json()["submissions"][0]
    assert sub["summary"]["progress"]["pages"][0]["model"] == "saved_answer"
    assert "wrong_stage_documents" in sub["summary"]["checks"]["unconfirmed_facts"]
    assert sub["recommended_amount_inr"] is None


def test_policies_are_listed_and_verified_by_a_person(client):
    policies = client.get("/policies", headers=OFFICER).json()
    assert len(policies) == 5
    assert all(p["rules_verified_at"] is None for p in policies)

    assert client.post("/policies/FIC-CORE/verify", headers=OFFICER).status_code == 403
    verified = client.post("/policies/FIC-CORE/verify", headers=ADMIN).json()
    assert verified["rules_verified_at"] is not None

    detail = client.get("/policies/FIC-CORE", headers=OFFICER).json()
    assert detail["rules"]["coverage"]["clause"]


def test_who_am_i_and_dev_user_list(client, settings):
    assert client.get("/me", headers=ADMIN).json()["role"] == "ADMIN"
    assert len(client.get("/dev/users").json()) == 4
    settings.environment = "production"
    assert client.get("/dev/users").status_code == 404


def test_page_image_is_served_to_staff_only(client, new_case):
    document = new_case()["submissions"][0]["documents"][0]
    url = f"/documents/{document['id']}/pages/1"
    # Page count is unknown until the worker has looked at the file; page 1 always exists.
    response = client.get(url, headers=OFFICER)
    assert response.status_code == 200 and response.content.startswith(b"\x89PNG")
    assert client.get(url, headers=DESK).status_code == 403
    assert client.get(f"/documents/{document['id']}/pages/2", headers=OFFICER).status_code == 404
    assert client.get(f"/documents/{document['id']}/pages/0", headers=OFFICER).status_code == 404


def test_metrics_count_decisions_against_the_deadline_and_the_recommendation(client, new_case):
    first, second = new_case(), new_case()
    new_case()
    approve = {"action": "APPROVE", "approved_amount_inr": "1000.00"}
    refer = {"action": "REFER_TO_CLAIMS_REVIEW", "note": "waiting period"}
    client.post(
        f"/submissions/{first['submissions'][0]['id']}/decision", json=approve, headers=OFFICER
    )
    client.post(
        f"/submissions/{second['submissions'][0]['id']}/decision", json=refer, headers=OFFICER
    )

    assert client.get("/metrics", headers=DESK).status_code == 403
    numbers = client.get("/metrics", headers=OFFICER).json()
    assert numbers["open"] == 1 and numbers["open_by_lane"] == {"NOT_CHECKED": 1}
    assert numbers["decided"] == 2 and numbers["decided_within_deadline"] == 2
    assert numbers["approvals"] == 1 and numbers["approvals_at_recommended_amount"] == 0
    assert numbers["open_past_deadline"] == 0
    assert numbers["median_minutes_to_decision"] is not None
