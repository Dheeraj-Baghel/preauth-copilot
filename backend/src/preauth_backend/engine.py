"""The rule engine: eligibility, warnings, deductions and lane for one stage of a claim.

Pure arithmetic on supplied facts and a policy's structured rules; no OCR, model or I/O.
RED means careful human review, never repudiation. Amounts are Decimal rupees, rounded
half-up to paise.

This is the same rule code that produced the answer keys in data/truth (it is kept in
step with datagen/src/preauth_datagen/adjudicate.py); tests replay every answer key.
"""

from __future__ import annotations

import re
from calendar import monthrange
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import ROUND_HALF_UP, Decimal

ZERO = Decimal("0.00")
PAISE = Decimal("0.01")
STAGE_MINUTES = {"PRE_AUTH": 60, "DISCHARGE": 180}
STANDARD_DEDUCTIONS = {
    *(f"NON_PAYABLE_LIST_{number}" for number in ("I", "II", "III", "IV")),
    "ROOM_RENT_EXCESS",
    "ROOM_RENT_PROPORTIONATE",
    "ICU_CAP_EXCESS",
    "SUB_LIMIT_EXCESS",
    "CO_PAY",
}


def money(value: Decimal | int | str) -> Decimal:
    return Decimal(str(value)).quantize(PAISE, rounding=ROUND_HALF_UP)


def normalise(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


def add_months(day: date, months: int) -> date:
    year, month = divmod(day.year * 12 + day.month - 1 + months, 12)
    return date(year, month + 1, min(day.day, monthrange(year, month + 1)[1]))


def deadline(stage: str, receipt: datetime) -> datetime:
    """Receipt time is immutable; queries are a separate workflow state."""
    return receipt + timedelta(minutes=STAGE_MINUTES[stage])


@dataclass(frozen=True)
class BillLine:
    id: str
    service_date: date
    category: str
    particulars: str
    quantity: int
    rate_inr: Decimal
    billed_amount: Decimal | None = None
    room_sensitive: bool = False

    @property
    def amount(self) -> Decimal:
        if self.billed_amount is not None:
            return money(self.billed_amount)
        return money(self.quantity * self.rate_inr)


@dataclass(frozen=True)
class Cover:
    continuous_from: date
    valid_from: date
    valid_through: date
    age_at_enrolment: int
    used_inr: Decimal = ZERO
    declared_ped: tuple[str, ...] = ()


@dataclass(frozen=True)
class PEDClue:
    """Structured annotation of a prior treatment clue; not proof of PED or fraud."""

    icd10: str
    treatment_on: date
    text: str


@dataclass(frozen=True)
class Claim:
    stage: str
    admission: date
    cover: Cover
    hospital_id: str
    hospital_in_network: bool
    room_category: str
    room_rates: Mapping[str, int]
    room_order: tuple[str, ...]
    diagnosis_code: str
    procedure_code: str
    procedure_diagnoses: tuple[str, ...]
    lines: tuple[BillLine, ...]
    stated_total: Decimal
    document_types: frozenset[str]
    accident: bool = False
    exclusion_codes: tuple[str, ...] = ()
    related_ped: tuple[str, ...] = ()
    ped_clues: tuple[PEDClue, ...] = ()
    identity_mismatches: tuple[str, ...] = ()
    eyes_treated: int = 0
    package_inr: Decimal | None = None


def item_index(items: Iterable[dict]) -> dict[str, tuple[str, int]]:
    """Index exact normalised names, not substrings (e.g. mask vs oxygen mask)."""
    result: dict[str, tuple[str, int]] = {}
    for item in items:
        key = item["list"], item["num"]
        for alias in [item["name"], *item["aliases"]]:
            name = normalise(alias)
            if result.setdefault(name, key) != key:
                raise ValueError(f"Ambiguous non-payable alias: {alias}")
    return result


def _reason(code: str, clause: str | None, detail: str) -> dict:
    return {"code": code, "policy_clause": clause, "detail": detail}


def _code_matches(candidate: str, codes: Iterable[str]) -> bool:
    # A category such as E11 may cover E11.9, but not another sibling of E11.9.
    return any(candidate == code or candidate.startswith(code + ".") for code in codes)


def eligibility(policy: dict, claim: Claim) -> dict:
    cover = claim.cover
    elapsed = (claim.admission - cover.continuous_from).days
    waits = policy["waiting_periods"]
    moratorium = claim.admission >= add_months(
        cover.continuous_from, policy["moratorium"]["months"]
    )
    reasons = []
    if not cover.continuous_from <= cover.valid_from <= claim.admission <= cover.valid_through:
        reasons.append(
            _reason(
                "POLICY_NOT_ACTIVE",
                policy["membership"]["clause"],
                "Admission is not in the member’s active term.",
            )
        )
    if cover.age_at_enrolment < policy["membership"]["min_age"]:
        reasons.append(
            _reason(
                "MEMBERSHIP_AGE",
                policy["membership"]["clause"],
                "Age at enrolment is below the schedule minimum.",
            )
        )
    for kind, code in [
        ("initial", "INITIAL_WAIT"),
        ("specific", "SPECIFIC_WAIT"),
        ("ped", "PED_WAIT"),
    ]:
        rule = waits[kind]
        if kind == "specific":
            days = max(
                (
                    d
                    for c, d in rule["days_by_icd10"].items()
                    if _code_matches(claim.diagnosis_code, [c])
                ),
                default=0,
            )
        elif kind == "ped" and not any(
            _code_matches(c, cover.declared_ped) for c in claim.related_ped
        ):
            continue
        else:
            days = rule["days"]
        if elapsed < days and not (claim.accident and rule.get("accident_exception", False)):
            reasons.append(
                _reason(code, rule["clause"], f"{elapsed} continuous days; {days} required.")
            )
    for code in claim.exclusion_codes:
        if code in policy["exclusions"]["codes"]:
            reasons.append(
                _reason(code, policy["exclusions"]["clause"], "Contract exclusion applies.")
            )
    if claim.identity_mismatches:
        status = "UNVERIFIED"
        reasons.insert(
            0,
            _reason(
                "IDENTITY_MISMATCH",
                policy["membership"]["clause"],
                "; ".join(claim.identity_mismatches),
            ),
        )
    elif reasons:
        status = "INELIGIBLE"
    else:
        status = "ELIGIBLE"
        reasons = [
            _reason("COVER_TESTS_PASSED", None, "No failed eligibility test on the supplied facts.")
        ]
    return {
        "status": status,
        "reasons": reasons,
        "continuous_days": elapsed,
        "moratorium_complete": moratorium,
    }


def _package_indices(
    policy: dict, claim: Claim, matching: list[tuple[str, int] | None]
) -> list[int]:
    categories = policy["tariff"]["package_categories"]
    adopted = policy["non_payables"]["lists"]
    return [
        i
        for i, line in enumerate(claim.lines)
        if line.category in categories and not (matching[i] and matching[i][0] in adopted)
    ]


def _warnings(policy: dict, claim: Claim, coverage: dict) -> list[dict]:
    warnings = []
    if not _code_matches(claim.diagnosis_code, claim.procedure_diagnoses):
        warnings.append(
            {
                "code": "DIAGNOSIS_PROCEDURE_MISMATCH",
                "detail": f"{claim.procedure_code} does not match {claim.diagnosis_code} "
                "in the fixture map.",
            }
        )
    lookback = add_months(
        claim.cover.continuous_from, -policy["waiting_periods"]["ped"]["lookback_months"]
    )
    for clue in claim.ped_clues:
        declared = _code_matches(clue.icd10, claim.cover.declared_ped) or any(
            _code_matches(c, [clue.icd10]) for c in claim.cover.declared_ped
        )
        if not declared and lookback <= clue.treatment_on < claim.cover.continuous_from:
            note = (
                " Moratorium complete: no non-disclosure deduction or contest on this clue."
                if coverage["moratorium_complete"]
                else " Verify the history and declaration; clue only."
            )
            warnings.append(
                {
                    "code": "UNDECLARED_PED_CLUE",
                    "icd10": clue.icd10,
                    "detail": clue.text + note,
                    "treatment_on": clue.treatment_on,
                }
            )
    if claim.stage == "DISCHARGE":
        groups = defaultdict(list)
        for line in claim.lines:
            key = (
                line.service_date,
                line.category,
                normalise(line.particulars),
                line.quantity,
                line.rate_inr,
                line.amount,
            )
            groups[key].append(line.id)
        for ids in groups.values():
            if len(ids) > 1:
                warnings.append(
                    {
                        "code": "DUPLICATE_LINE",
                        "bill_lines": ids,
                        "detail": "Same date, charge, quantity, rate and amount; "
                        "confirm, do not auto-remove.",
                    }
                )
    return warnings


def _daily_cap(rule: dict, sum_insured: Decimal, claim: Claim) -> Decimal | None:
    match rule["type"]:
        case "none":
            return None
        case "percent_of_sum_insured":
            return money(sum_insured * Decimal(str(rule["value"])) / 100)
        case "fixed_inr":
            return money(rule["value"])
        case "max_category":
            order = claim.room_order
            if order.index(claim.room_category) > order.index(rule["value"]):
                return money(claim.room_rates[rule["value"]])
            return None
        case unknown:
            raise ValueError(f"Unknown daily cap type: {unknown}")


class _Ledger:
    def __init__(self, lines: tuple[BillLine, ...]):
        self.lines = lines
        self.remaining = [line.amount for line in lines]
        self.deductions: list[dict] = []

    def deduct(
        self, code: str, amount: Decimal, indices: Iterable[int], clause: str, calculation: str
    ) -> None:
        """Allocate an aggregate cut using rounded cumulative shares in bill order."""
        indices = list(indices)
        base = sum((self.remaining[i] for i in indices), ZERO)
        amount = money(amount)
        if amount <= ZERO:
            return
        if amount > base:
            raise ValueError(f"{code}: deduction exceeds remaining amount")
        allocated = prefix = ZERO
        affected = {}
        for i in indices:
            prefix += self.remaining[i]
            next_allocated = money(amount * prefix / base)
            cut = next_allocated - allocated
            if cut:
                affected[self.lines[i].id] = cut
                self.remaining[i] -= cut
            allocated = next_allocated
        self.deductions.append(
            {
                "code": code,
                "amount": amount,
                "bill_lines": list(affected),
                "line_amounts": affected,
                "policy_clause": clause,
                "calculation": calculation,
            }
        )

    @property
    def total(self) -> Decimal:
        return sum(self.remaining, ZERO)


def _price(
    policy: dict,
    claim: Claim,
    matching: list[tuple[str, int] | None],
    package_hit: bool,
    package_indices: list[int],
) -> tuple[_Ledger, Decimal]:
    ledger = _Ledger(claim.lines)
    all_indices = range(len(claim.lines))
    coverage = policy["coverage"]
    sum_insured = money(coverage["sum_insured_inr"])
    remaining_si = max(ZERO, sum_insured - claim.cover.used_inr)
    nonpay = policy["non_payables"]
    rider = nonpay["consumables_rider"]
    for i, match in enumerate(matching):
        if match is None:
            continue
        number, item = match
        if number not in nonpay["lists"] or (
            number == "I" and rider["included"] and item in rider["covered_list_i_nums"]
        ):
            continue
        detail = (
            "optional item not covered"
            if number == "I"
            else "already bundled; not payable separately"
        )
        ledger.deduct(
            f"NON_PAYABLE_LIST_{number}",
            ledger.remaining[i],
            [i],
            nonpay["clause"],
            f"List {number} item {item}: {detail}; full separate charge.",
        )

    gross_room = allowed_room = ZERO
    for category, key, code in [
        ("room", "room_rent_cap", "ROOM_RENT_EXCESS"),
        ("icu", "icu_cap", "ICU_CAP_EXCESS"),
    ]:
        rule = policy[key]
        cap = _daily_cap(rule, sum_insured, claim)
        for i, line in enumerate(claim.lines):
            if line.category != category:
                continue
            before = ledger.remaining[i]
            if cap is not None:
                ledger.deduct(
                    code,
                    before - cap * line.quantity,
                    [i],
                    rule["clause"],
                    f"{before} - ({cap} × {line.quantity} billed day(s)).",
                )
            if category == "room":
                gross_room += before
                allowed_room += ledger.remaining[i]

    pro = policy["proportionate_deduction"]
    if pro["enabled"] and ZERO <= allowed_room < gross_room:
        for i, line in enumerate(claim.lines):
            if (
                line.category not in pro["associated_categories"]
                or line.category in pro["excluded_categories"]
                or (pro["requires_differential_billing"] and not line.room_sensitive)
            ):
                continue
            before = ledger.remaining[i]
            allowed = money(before * allowed_room / gross_room)
            ledger.deduct(
                "ROOM_RENT_PROPORTIONATE",
                before - allowed,
                [i],
                pro["clause"],
                f"{before} - round({before} × {allowed_room}/{gross_room}) [eligible/actual].",
            )

    if package_hit:
        allowed = sum((ledger.remaining[i] for i in package_indices), ZERO)
        ledger.deduct(
            "TARIFF_VARIANCE",
            allowed - claim.package_inr,
            package_indices,
            policy["tariff"]["clause"],
            f"Residual package charges {allowed} - agreed tariff {claim.package_inr}.",
        )
    sub = policy["sub_limits"]["procedures"].get(claim.procedure_code)
    if sub:
        units = claim.eyes_treated if sub["basis"] == "per_eye" else 1
        if units < 1:
            raise ValueError("A per-eye sub-limit requires treated eye count")
        maximum = money(sub["amount_inr"]) * units
        ledger.deduct(
            "SUB_LIMIT_EXCESS",
            ledger.total - maximum,
            all_indices,
            policy["sub_limits"]["clause"],
            f"{ledger.total} - {sub['amount_inr']} × {units} ({sub['basis']}).",
        )
    copay = Decimal(str(policy["co_pay"]["percent"]))
    ledger.deduct(
        "CO_PAY",
        ledger.total * copay / 100,
        all_indices,
        policy["co_pay"]["clause"],
        f"{ledger.total} × {copay}%.",
    )
    ledger.deduct(
        "SUM_INSURED_EXHAUSTED",
        ledger.total - remaining_si,
        all_indices,
        coverage["clause"],
        f"{ledger.total} - remaining annual limit {remaining_si}.",
    )
    return ledger, remaining_si


def adjudicate(
    policy: dict, claim: Claim, non_payable_index: Mapping[str, tuple[str, int]]
) -> dict:
    """Check one stage and price the estimate or final bill, without an authorisation."""
    if len({line.id for line in claim.lines}) != len(claim.lines):
        raise ValueError("Accounting line IDs must be distinct even for suspected duplicates")
    if any(line.quantity < 1 or line.rate_inr < 0 or line.amount < 0 for line in claim.lines):
        raise ValueError("Negative charges and credits are not supported in these fixtures")
    result = eligibility(policy, claim)
    network = claim.hospital_in_network and claim.hospital_id in policy["network"]["hospital_ids"]
    required = policy["required_documents"][claim.stage]
    missing = [name for name in required if name not in claim.document_types]
    actual = sum((line.amount for line in claim.lines), ZERO)
    bad_extensions = [
        line.id for line in claim.lines if line.amount != money(line.quantity * line.rate_inr)
    ]
    totals_ok = not bad_extensions and actual == claim.stated_total
    matching = [non_payable_index.get(normalise(line.particulars)) for line in claim.lines]
    package_indices = _package_indices(policy, claim, matching)
    pkg_total = sum((claim.lines[i].amount for i in package_indices), ZERO)
    threshold = Decimal(str(policy["tariff"]["tolerance_percent"]))
    package_hit = bool(
        network
        and claim.package_inr is not None
        and pkg_total > claim.package_inr * (1 + threshold / 100)
    )
    warnings = _warnings(policy, claim, result)
    if package_hit:
        warnings.append(
            {
                "code": "TARIFF_ABOVE_TOLERANCE",
                "bill_lines": [claim.lines[i].id for i in package_indices],
                "detail": f"Package scope {pkg_total} vs agreed {claim.package_inr}; "
                f"exceeds {threshold}% tolerance.",
            }
        )

    reasons = [] if result["status"] == "ELIGIBLE" else [r["code"] for r in result["reasons"]]
    if not network:
        reasons.append("NON_NETWORK")
    if missing:
        reasons.append("MISSING_MANDATORY_DOCUMENT")
    if not totals_ok:
        reasons.append("TOTALS_MISMATCH")
    reasons += [w["code"] for w in warnings]

    if missing or not totals_ok or result["status"] == "UNVERIFIED":
        status, payable, deductions = "HELD", None, []
    elif result["status"] == "INELIGIBLE":
        status, payable, deductions = "EXCLUDED", ZERO, []
    else:
        ledger, limit = _price(policy, claim, matching, package_hit, package_indices)
        status, payable, deductions = "PROVISIONAL", ledger.total, ledger.deductions
        if limit == ZERO or any(d["code"] == "SUM_INSURED_EXHAUSTED" for d in deductions):
            reasons.append("SUM_INSURED_EXHAUSTED")
    codes = list(dict.fromkeys(d["code"] for d in deductions))
    if reasons or any(code not in STANDARD_DEDUCTIONS for code in codes):
        lane = "RED"
    elif codes:
        lane, reasons = "AMBER", codes
    else:
        lane, reasons = "GREEN", ["CHECKS_CLEAR"]
    return {
        "eligibility": result,
        "network": network,
        "missing_documents": missing,
        "totals": {
            "stated_inr": claim.stated_total,
            "line_sum_inr": actual,
            "consistent": totals_ok,
            "bad_extensions": bad_extensions,
        },
        "warnings": warnings,
        "deductions": deductions,
        "payable_amount": payable,
        "pricing_status": status,
        "expected_lane": lane,
        "routing_reasons": list(dict.fromkeys(reasons)),
        "human_decision_required": True,
    }
