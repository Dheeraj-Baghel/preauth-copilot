"""Replays every answer key in data/truth through the backend's rule engine."""

import json
from datetime import date, datetime
from decimal import Decimal

import pytest

from preauth_backend import engine
from preauth_backend.config import REPO_ROOT
from preauth_backend.reference import Reference

REFERENCE = Reference.load(REPO_ROOT / "data" / "reference")
TRUTHS = sorted((REPO_ROOT / "data" / "truth").glob("*.json"))
FORM = "pre_auth/cashless_request.pdf"
SCHEDULE = "pre_auth/member_schedule.pdf"


def plain(node):
    """Engine output as the JSON the answer keys store, without citation fields."""
    if isinstance(node, dict):
        return {k: plain(v) for k, v in node.items() if k not in {"evidence", "tariff_reference"}}
    if isinstance(node, (list, tuple)):
        return [plain(v) for v in node]
    if isinstance(node, Decimal):
        return int(node) if node == node.to_integral_value() else float(node)
    if isinstance(node, (date, datetime)):
        return node.isoformat()
    return node


def claim_from_truth(truth: dict, stage: str) -> engine.Claim:
    def field(path, name):
        return truth["documents"][path]["fields"][name]["value"]

    def day(name):
        return date.fromisoformat(field(SCHEDULE, name))

    facts = truth["facts"]
    hospital = REFERENCE.hospitals[truth["hospital_id"]]
    procedure = facts["stages"][stage]["procedure_code"]
    source = truth["pre_auth_estimate" if stage == "PRE_AUTH" else "bill"]
    package = REFERENCE.package_inr(truth["hospital_id"], procedure)
    return engine.Claim(
        stage=stage,
        admission=datetime.fromisoformat(truth["admission_at"]).date(),
        cover=engine.Cover(
            day("continuous_since"),
            day("valid_from"),
            day("valid_through"),
            field(SCHEDULE, "age_at_enrolment"),
            engine.money(field(SCHEDULE, "used_inr")),
            tuple(field(SCHEDULE, "declared_ped")),
        ),
        hospital_id=truth["hospital_id"],
        hospital_in_network=hospital["network"],
        room_category=facts["room_category"],
        room_rates=hospital["rooms"],
        room_order=REFERENCE.room_order,
        diagnosis_code=facts["diagnosis_code"],
        procedure_code=procedure,
        procedure_diagnoses=tuple(REFERENCE.procedures[procedure]["diagnoses"]),
        lines=tuple(
            engine.BillLine(
                line["id"],
                date.fromisoformat(line["service_date"]),
                line["category"],
                line["particulars"],
                line["quantity"],
                engine.money(line["rate_inr"]),
                engine.money(line["amount_inr"]),
                line["room_sensitive"],
            )
            for line in source["lines"]
        ),
        stated_total=engine.money(source["stated_total_inr"]),
        document_types=frozenset(
            d["type"]
            for d in truth["documents"].values()
            if d["stage"] == stage and d["role"] == "hospital_submission"
        ),
        accident=facts["accident"],
        exclusion_codes=tuple(facts["exclusion_codes"]),
        related_ped=tuple(facts["related_ped"]),
        ped_clues=tuple(
            engine.PEDClue(c["icd10"], date.fromisoformat(c["treatment_on"]), c["text"])
            for c in facts["ped_clues"]
        ),
        identity_mismatches=tuple(
            f"Request {label} differs from the member schedule."
            for key, label in [("patient_name", "patient name"), ("policy_number", "policy number")]
            if field(FORM, key) != field(SCHEDULE, key)
        ),
        eyes_treated=facts["stages"][stage]["eyes_treated"],
        package_inr=engine.money(package) if package is not None else None,
    )


@pytest.mark.parametrize("path", TRUTHS, ids=lambda p: p.stem)
@pytest.mark.parametrize("stage", ["PRE_AUTH", "DISCHARGE"])
def test_engine_reproduces_the_answer_key(path, stage):
    truth = json.loads(path.read_text(encoding="utf-8"))
    policy = REFERENCE.policies[truth["policy_id"]]
    result = engine.adjudicate(policy, claim_from_truth(truth, stage), REFERENCE.non_payables)
    assert plain(result) == plain(truth["adjudication"][stage])


def test_all_fifty_cases_are_covered():
    assert len(TRUTHS) == 50
