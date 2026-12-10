from tests.conftest import DESK, OFFICER, SUPERVISOR, sample_files


def decide(client, submission_id, headers=OFFICER, **body):
    return client.post(f"/submissions/{submission_id}/decision", json=body, headers=headers)


def status_of(client, case_id, index=0):
    return client.get(f"/cases/{case_id}", headers=OFFICER).json()["submissions"][index]


def test_approve_stores_the_exact_amount_and_closes_the_submission(client, new_case):
    case = new_case()
    submission_id = case["submissions"][0]["id"]

    response = decide(client, submission_id, action="APPROVE", approved_amount_inr="115000.50")
    assert response.status_code == 201, response.text
    assert response.json()["approved_amount_inr"] == "115000.50"

    submission = status_of(client, case["id"])
    assert submission["status"] == "APPROVED"
    assert submission["decisions"][0]["action"] == "APPROVE"

    again = decide(
        client, submission_id, headers=SUPERVISOR, action="APPROVE", approved_amount_inr="1"
    )
    assert again.status_code == 409


def test_decision_input_rules(client, new_case):
    submission_id = new_case()["submissions"][0]["id"]

    assert decide(client, submission_id, action="APPROVE").status_code == 422
    assert (
        decide(client, submission_id, action="APPROVE", approved_amount_inr="-5").status_code == 422
    )
    assert (
        decide(client, submission_id, action="APPROVE", approved_amount_inr="10.005").status_code
        == 422
    )
    assert decide(client, submission_id, action="QUERY").status_code == 422
    assert decide(client, submission_id, action="QUERY", note="  ").status_code == 422
    assert (
        decide(client, submission_id, action="QUERY", note="x", approved_amount_inr="1").status_code
        == 422
    )
    # There is no way to reject through the API.
    assert decide(client, submission_id, action="REJECT", note="no").status_code == 422


def test_referral_goes_to_claims_review_not_rejection(client, new_case):
    case = new_case()
    response = decide(
        client,
        case["submissions"][0]["id"],
        action="REFER_TO_CLAIMS_REVIEW",
        note="Admission inside the initial waiting period",
    )
    assert response.status_code == 201
    assert status_of(client, case["id"])["status"] == "REFERRED"


def test_query_keeps_the_deadline_and_new_documents_requeue_the_submission(client, new_case):
    case = new_case()
    before = case["submissions"][0]

    assert (
        decide(
            client, before["id"], action="QUERY", note="Please send the ultrasound report"
        ).status_code
        == 201
    )
    queried = status_of(client, case["id"])
    assert queried["status"] == "QUERY_RAISED"
    assert queried["deadline_at"] == before["deadline_at"]

    response = client.post(
        f"/submissions/{before['id']}/documents",
        files=[file for file in sample_files() if file[1][0] == "investigation_1.pdf"],
        headers=DESK,
    )
    assert response.status_code == 200, response.text
    after = status_of(client, case["id"])
    assert after["status"] == "RECEIVED"
    assert after["deadline_at"] == before["deadline_at"]
    assert len(after["documents"]) == len(before["documents"]) + 1

    assert (
        decide(client, before["id"], action="APPROVE", approved_amount_inr="5000").status_code
        == 201
    )
    late = client.post(
        f"/submissions/{before['id']}/documents",
        files=sample_files("discharge", limit=1),
        headers=DESK,
    )
    assert late.status_code == 409


def test_audit_trail_records_who_did_what(client, new_case):
    case = new_case()
    decide(client, case["submissions"][0]["id"], action="APPROVE", approved_amount_inr="2500")

    events = client.get(f"/cases/{case['id']}/audit", headers=OFFICER).json()
    assert [e["action"] for e in events] == [
        "case.created",
        "submission.received",
        "submission.decided",
    ]
    received, decided = events[1], events[2]
    assert len(received["detail"]["documents"]) == len(case["submissions"][0]["documents"])
    assert decided["detail"]["approved_amount_inr"] == "2500"
    assert decided["detail"]["decided_after_deadline"] is False
    assert decided["actor_id"] != received["actor_id"]
