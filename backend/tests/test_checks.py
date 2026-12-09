"""Everything after reading: facts from documents, the four checks, lane, saved results.

Each of the 50 synthetic cases is loaded as if every page had been read correctly, with
the values in their printed wording. The outcome must equal the answer key.
"""

import json
import uuid
from datetime import date, timedelta
from decimal import Decimal

import pytest
from sqlalchemy import select

from preauth_backend import checks, facts
from preauth_backend.config import REPO_ROOT
from preauth_backend.models import (
    BillLine,
    Case,
    CheckResult,
    Deduction,
    Document,
    ExtractedField,
    FieldStatus,
    Policy,
    Stage,
    Submission,
    SubmissionStatus,
    User,
    utcnow,
)
from preauth_backend.reference import Reference
from preauth_backend.worker import run_once
from tests.conftest import DESK, OFFICER

REFERENCE = Reference.load(REPO_ROOT / "data" / "reference")
TRUTHS = sorted((REPO_ROOT / "data" / "truth").glob("*.json"))
EXTRA_FLAG = "CLINICAL_NOTE_UNVERIFIED"
# What the reader is asked to extract from each document type.
READ = {
    "pre_auth_form": [
        "hospital_name",
        "patient_name",
        "member_id",
        "policy_number",
        "admission_at",
        "icd10",
        "accident",
        "procedure_code",
        "room_category",
        "eyes_treated",
        "estimated_total_inr",
    ],
    "admission_note": ["patient_name", "member_id", "past_history", "home_medications"],
    "discharge_summary": [
        "hospital_name",
        "patient_name",
        "member_id",
        "policy_number",
        "admission_at",
        "icd10",
        "procedure_code",
        "eyes_treated",
    ],
    "final_bill": [
        "hospital_name",
        "patient_name",
        "member_id",
        "policy_number",
        "room_category",
        "admission_date",
        "stated_total_inr",
    ],
    "investigation": ["patient_name", "member_id"],
    "id_card": ["patient_name", "member_id"],
}


def load(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def add_as_read(session, case: Case, truth: dict, stage: Stage, received) -> Submission:
    """One stage of a case, as the reader would leave it after reading every page right."""
    submission = Submission(
        id=uuid.uuid4(),
        case_id=case.id,
        stage=stage,
        received_at=received,
        deadline_at=received + timedelta(hours=1),
        summary={"reading": {"page_results": [{"issues": []}]}},
    )
    session.add(submission)
    session.flush()
    by_path = {}
    for path, source in truth["documents"].items():
        if source["stage"] != stage.value or source["role"] != "hospital_submission":
            continue
        document = Document(
            id=uuid.uuid4(),
            submission_id=submission.id,
            filename=path.split("/")[-1],
            content_type="application/pdf",
            size_bytes=1,
            sha256="0" * 64,
            storage_key=path,
            doc_type=source["type"],
            page_count=source["page_count"],
        )
        session.add(document)
        session.flush()
        by_path[path] = document
        for name in READ[source["type"]]:
            if name in source["fields"]:
                value = source["fields"][name]
                session.add(
                    ExtractedField(
                        document_id=document.id,
                        name=name,
                        value=str(value.get("printed", value["value"])),
                        page=value["page"],
                        status=FieldStatus.AUTO,
                    )
                )
    session.flush()
    pre = stage == Stage.PRE_AUTH
    for line in truth["pre_auth_estimate" if pre else "bill"]["lines"]:
        session.add(
            BillLine(
                submission_id=submission.id,
                document_id=by_path[line["source"]["document"]].id,
                page=line["source"]["page"],
                line_ref=line["id"],
                # An estimate has no section headings or dates; a final bill has both.
                category=None if pre else line["category"],
                service_date=None if pre else date.fromisoformat(line["service_date"]),
                particulars=line["particulars"],
                quantity=line["quantity"],
                rate_paise=round(line["rate_inr"] * 100),
                amount_paise=round(line["amount_inr"] * 100),
            )
        )
    session.flush()
    return submission


@pytest.fixture
def session(session_factory):
    with session_factory() as session:
        for policy in session.scalars(select(Policy)):
            policy.rules_verified_at = utcnow()
        session.commit()
        yield session


def new_case(session) -> Case:
    user = session.scalars(select(User)).first()
    case = Case(id=uuid.uuid4(), ref="C-" + uuid.uuid4().hex[:8].upper(), created_by=user.id)
    session.add(case)
    session.flush()
    return case


@pytest.mark.parametrize("path", TRUTHS, ids=lambda p: p.stem)
def test_checks_match_the_answer_key_when_every_page_is_read_correctly(path, session):
    truth = load(path)
    case = new_case(session)
    now = utcnow()
    for offset, stage in enumerate((Stage.PRE_AUTH, Stage.DISCHARGE)):
        submission = add_as_read(session, case, truth, stage, now + timedelta(hours=offset))
        outcome = checks.run(session, submission, REFERENCE)
        session.flush()
        expected = truth["adjudication"][stage.value]

        assert outcome["pricing_status"] == expected["pricing_status"], stage
        assert submission.lane.value == expected["expected_lane"], (stage, outcome)
        # The only allowed difference: a missing admission note adds a review flag.
        ignore = {EXTRA_FLAG, "CHECKS_CLEAR"}
        assert [r for r in outcome["routing_reasons"] if r not in ignore] == [
            r for r in expected["routing_reasons"] if r not in ignore
        ]
        payable = expected["payable_amount"]
        assert submission.recommended_amount_inr == (
            None if payable is None else Decimal(str(payable)).quantize(Decimal("0.01"))
        )
        saved = session.scalars(
            select(Deduction).where(Deduction.submission_id == submission.id)
        ).all()
        assert sorted((d.code, d.amount_inr, tuple(d.bill_line_refs)) for d in saved) == sorted(
            (d["code"], Decimal(str(d["amount"])).quantize(Decimal("0.01")), tuple(d["bill_lines"]))
            for d in expected["deductions"]
        )
        if expected["pricing_status"] == "PROVISIONAL":  # every rupee is accounted for
            cut = sum((d.amount_inr for d in saved), Decimal(0))
            assert cut + submission.recommended_amount_inr == Decimal(
                str(expected["totals"]["stated_inr"])
            )
        assert submission.summary["draft_reply"].startswith("Subject: Cashless")
        assert submission.summary["human_review_required"] is True


def test_derived_line_facts_match_every_answer_key():
    for path in TRUTHS:
        truth = load(path)
        hospital = REFERENCE.hospitals[truth["hospital_id"]]
        bill = truth["bill"]["lines"]
        has_icu = any(line["category"] == "icu" for line in bill)
        for line in bill:
            linked = facts.is_room_linked(line["particulars"], hospital, has_icu, REFERENCE)
            assert linked == line["room_sensitive"], (path.stem, line["id"])
        for line in truth["pre_auth_estimate"]["lines"]:
            assert facts.estimate_category(line["particulars"], REFERENCE) == (
                line["category"],
                line["room_sensitive"],
            ), (path.stem, line["id"])
        note = truth["documents"].get("pre_auth/admission_note.pdf")
        text = note["fields"]["home_medications"]["value"] if note else None
        clues = [(c.icd10, c.treatment_on.isoformat()) for c in facts.ped_clues(text, REFERENCE)]
        assert clues == [(c["icd10"], c["treatment_on"]) for c in truth["facts"]["ped_clues"]]


def test_an_unconfirmed_value_stops_the_rules_until_a_reviewer_corrects_it(
    client, session, session_factory, storage
):
    truth = load(REPO_ROOT / "data" / "truth" / "PA-007.json")
    case = new_case(session)
    submission = add_as_read(session, case, truth, Stage.PRE_AUTH, utcnow())
    room = session.scalars(
        select(ExtractedField).where(ExtractedField.name == "room_category")
    ).one()
    room.status = FieldStatus.NEEDS_REVIEW  # the reader could not confirm it against the page
    submission.status = SubmissionStatus.READY_FOR_REVIEW
    checks.run(session, submission, REFERENCE)
    session.commit()

    assert submission.lane.value == "RED" and submission.recommended_paise is None
    assert submission.summary["checks"]["unconfirmed_facts"] == ["room_category"]
    flagged = session.scalars(select(CheckResult).where(CheckResult.status == "FLAG")).all()
    assert [(c.gate, c.code, c.detail) for c in flagged] == [
        (1, "FACT_NOT_CONFIRMED", "room_category")
    ]

    url = f"/fields/{room.id}"
    assert client.patch(url, json={"value": "Single"}, headers=DESK).status_code == 403
    assert client.patch(url, json={"value": "Single"}, headers=OFFICER).status_code == 200
    assert run_once(session_factory, storage, "test-worker")

    session.expire_all()
    expected = truth["adjudication"]["PRE_AUTH"]
    assert submission.lane.value == expected["expected_lane"]
    assert float(submission.recommended_amount_inr) == expected["payable_amount"]
    events = client.get(f"/cases/{case.id}/audit", headers=OFFICER).json()
    corrected = [e for e in events if e["action"] == "field.corrected"]
    assert corrected and "Single" not in json.dumps(corrected)  # values stay out of the log


def test_unconfirmed_policy_rules_are_not_used(session):
    for policy in session.scalars(select(Policy)):
        policy.rules_verified_at = None
    truth = load(REPO_ROOT / "data" / "truth" / "PA-001.json")
    submission = add_as_read(session, new_case(session), truth, Stage.PRE_AUTH, utcnow())
    outcome = checks.run(session, submission, REFERENCE)
    assert outcome["unconfirmed_facts"] == ["policy_rules_not_confirmed"]
    assert submission.lane.value == "RED" and submission.recommended_paise is None


def test_rupees_use_indian_grouping():
    assert checks.rupees(Decimal("115000")) == "Rs. 1,15,000.00"
    assert checks.rupees(Decimal("999.5")) == "Rs. 999.50"
    assert checks.rupees(Decimal("12345678.90")) == "Rs. 1,23,45,678.90"
