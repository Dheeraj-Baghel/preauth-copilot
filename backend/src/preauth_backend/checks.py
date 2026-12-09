"""Run the four checks on a submission and save the outcome for the reviewer.

1 documents and totals, 2 eligibility, 3 warnings, 4 the money. The result is a
recommendation and a review lane. It never approves or refuses anything.
"""

from decimal import Decimal

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from . import audit, engine, facts
from .models import (
    BillLine,
    CheckResult,
    CheckStatus,
    Deduction,
    Lane,
    Submission,
    inr_to_paise,
)
from .reference import Reference

PASS, FLAG = CheckStatus.PASS, CheckStatus.FLAG


def rupees(amount: Decimal) -> str:
    """Indian digit grouping: 1,15,000.00"""
    whole, paise = f"{amount:.2f}".split(".")
    head, tail = whole[:-3], whole[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return "Rs. " + ",".join([*groups, tail]) + "." + paise


def draft_reply(submission: Submission, result: dict | None, problems: list[str]) -> str:
    """A draft for the reviewer to edit. Nothing is sent by the system."""
    stage = "pre-authorisation" if submission.stage.value == "PRE_AUTH" else "discharge"
    head = f"Subject: Cashless {stage} request {submission.case.ref}\n\n"
    if result is None:
        return (
            head + "We are reviewing your request and could not confirm the following from the "
            "documents received: "
            + ", ".join(p.replace("_", " ") for p in problems)
            + ". Please send clear copies of the "
            "relevant pages so that we can complete the review."
        )
    if result["missing_documents"]:
        return (
            head
            + "To complete the review we need the following documents: "
            + ", ".join(name.replace("_", " ") for name in result["missing_documents"])
            + "."
        )
    if result["pricing_status"] == "HELD":
        return (
            head
            + "We could not reconcile the request as submitted. "
            + (
                f"The stated total is {rupees(result['totals']['stated_inr'])} but the itemised "
                f"lines add up to {rupees(result['totals']['line_sum_inr'])}. "
                if not result["totals"]["consistent"]
                else "The patient or policy details differ from our records. "
            )
            + "Please confirm or send a corrected copy."
        )
    if result["pricing_status"] == "EXCLUDED":
        return (
            head + "This request has been referred for further review under the policy terms "
            "(clause "
            + ", ".join(
                dict.fromkeys(
                    r["policy_clause"]
                    for r in result["eligibility"]["reasons"]
                    if r["policy_clause"]
                )
            )
            + "). We will write to you once the review is complete."
        )
    lines = [
        f"- {d['code'].replace('_', ' ').title()}: {rupees(d['amount'])} (policy clause "
        f"{d['policy_clause']})"
        for d in result["deductions"]
    ]
    body = (
        f"Amount requested: {rupees(result['totals']['stated_inr'])}\n"
        f"Amount proposed for authorisation: {rupees(result['payable_amount'])}\n"
    )
    if lines:
        body += "\nAmounts not payable under the policy:\n" + "\n".join(lines) + "\n"
    return head + body + "\nThis is subject to the policy terms and the final bill."


def _evidence(lines: dict[str, BillLine], refs, amounts: dict | None = None) -> dict:
    return {
        "lines": [
            {
                "ref": ref,
                "document_id": str(lines[ref].document_id),
                "page": lines[ref].page,
                "bbox": lines[ref].bbox,
                "particulars": lines[ref].particulars,
                **({"amount_inr": str(amounts[ref])} if amounts else {}),
            }
            for ref in refs
            if ref in lines
        ]
    }


def run(session: Session, submission: Submission, reference: Reference) -> dict:
    """Recompute the checks from the facts currently on record. Safe to run again."""
    session.execute(delete(CheckResult).where(CheckResult.submission_id == submission.id))
    session.execute(delete(Deduction).where(Deduction.submission_id == submission.id))
    found = facts.build(session, submission, reference)
    case = submission.case  # show who and where in the work list once we know
    if found.member is not None:
        case.member_id = found.member.member_id
        case.patient_name = found.member.name
        case.policy_id = found.member.policy_id
        case.policy_number = found.member.policy_number
    if found.hospital_id:
        case.hospital_id = found.hospital_id
    result = None
    if found.claim is not None:
        try:
            result = engine.adjudicate(found.policy, found.claim, reference.non_payables)
        except ValueError as exc:  # facts the rules cannot price, such as a negative charge
            found.problems.append(f"rules_could_not_run: {exc}")

    def check(gate, code, status, detail=None, clause=None, evidence=None):
        session.add(
            CheckResult(
                submission_id=submission.id,
                gate=gate,
                code=code,
                status=status,
                detail=detail,
                policy_clause=clause,
                evidence=evidence,
            )
        )

    if result is None:
        for problem in found.problems:
            check(1, "FACT_NOT_CONFIRMED", FLAG, problem)
        submission.lane = Lane.RED
        submission.recommended_paise = None
        outcome = {
            "pricing_status": "NOT_RUN",
            "lane": "RED",
            "routing_reasons": ["FACTS_NOT_CONFIRMED", *found.review_flags],
            "unconfirmed_facts": found.problems,
            "payable_amount_inr": None,
        }
        reply = draft_reply(submission, None, found.problems)
    else:
        rows = {
            row.line_ref: row
            for row in session.scalars(
                select(BillLine).where(BillLine.submission_id == submission.id)
            )
        }
        clause = found.policy["required_documents"]["clause"]
        missing = result["missing_documents"]
        check(
            1,
            "REQUIRED_DOCUMENTS",
            FLAG if missing else PASS,
            "Missing: " + ", ".join(missing) if missing else "All required documents received.",
            clause,
        )
        totals = result["totals"]
        check(
            1,
            "TOTALS",
            PASS if totals["consistent"] else FLAG,
            f"Stated {totals['stated_inr']}; lines add up to {totals['line_sum_inr']}.",
            evidence={"bad_extensions": totals["bad_extensions"]},
        )
        for reason in result["eligibility"]["reasons"]:
            passed = reason["code"] == "COVER_TESTS_PASSED"
            check(
                2,
                reason["code"],
                PASS if passed else FLAG,
                reason["detail"],
                reason["policy_clause"],
            )
        check(
            2,
            "NETWORK",
            PASS if result["network"] else FLAG,
            f"Hospital {found.claim.hospital_id} is "
            + ("in" if result["network"] else "not in")
            + " the policy's network.",
            found.policy["network"]["clause"],
        )
        for warning in result["warnings"]:
            check(
                3,
                warning["code"],
                FLAG,
                warning["detail"],
                evidence=_evidence(rows, warning.get("bill_lines", [])),
            )
        for flag in found.review_flags:
            check(3, flag, FLAG, "The admission note could not be read reliably; check it by hand.")
        if not result["warnings"] and not found.review_flags:
            check(3, "NO_WARNINGS", PASS, "No clinical, tariff or duplicate-line warning.")
        payable = result["payable_amount"]
        check(
            4,
            "PRICING_" + result["pricing_status"],
            PASS if result["pricing_status"] == "PROVISIONAL" else FLAG,
            f"Proposed payable {payable}." if payable is not None else "No amount proposed.",
        )
        for d in result["deductions"]:
            session.add(
                Deduction(
                    submission_id=submission.id,
                    code=d["code"],
                    amount_paise=inr_to_paise(d["amount"]),
                    bill_line_refs=d["bill_lines"],
                    policy_clause=d["policy_clause"],
                    calculation=d["calculation"],
                    evidence=_evidence(rows, d["bill_lines"], d["line_amounts"]),
                )
            )
        lane = "RED" if found.review_flags else result["expected_lane"]
        reasons = list(dict.fromkeys([*result["routing_reasons"], *found.review_flags]))
        if found.review_flags:
            reasons = [r for r in reasons if r != "CHECKS_CLEAR"]
        submission.lane = Lane(lane)
        submission.recommended_paise = inr_to_paise(payable) if payable is not None else None
        outcome = {
            "pricing_status": result["pricing_status"],
            "lane": lane,
            "routing_reasons": reasons,
            "unconfirmed_facts": [],
            "payable_amount_inr": str(payable) if payable is not None else None,
            "eligibility": result["eligibility"]["status"],
        }
        reply = draft_reply(submission, result, [])

    submission.summary = {
        **(submission.summary or {}),
        "checks": outcome,
        "draft_reply": reply,
        "human_review_required": True,
    }
    audit.record(
        session,
        "submission.checked",
        "submission",
        submission.id,
        case_id=submission.case_id,
        detail=outcome,
    )
    return outcome
