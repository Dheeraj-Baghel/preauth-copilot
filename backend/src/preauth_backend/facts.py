"""Turn what was read from the documents into the facts the rule engine needs.

A fact is used only if its source value was corroborated by OCR or corrected by a
person. Anything else is reported as a problem, and the engine is not run on guesses.
Cover facts come from the insurer's own member record, never from the hospital's form.
"""

import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import document_stages, engine
from .models import (
    BillLine,
    Document,
    ExtractedField,
    FieldStatus,
    Member,
    Policy,
    Stage,
    Submission,
    paise_to_inr,
)
from .reference import Reference

ICD10 = re.compile(r"\b([A-Z]\d{2}(?:\.\d{1,2})?)\b")
PRINTED_DATE = re.compile(r"\b(\d{1,2})-([A-Za-z]{3})-(\d{4})\b")
RX_DATE = re.compile(r"\bdated\s+(\d{1,2}-[A-Za-z]{3}-\d{4})\b", re.IGNORECASE)
LIST_CATEGORY = {"I": "consumables", "II": "room", "III": "ot", "IV": "admin"}
ROOM_LINKED_SUFFIX = "room linked"
# The letterhead is printed on every page; any corroborated reading of it will do.
HOSPITAL_DOCUMENTS = (
    "pre_auth_form",
    "discharge_summary",
    "final_bill",
    "admission_note",
    "investigation",
    "id_card",
)


@dataclass
class Facts:
    claim: engine.Claim | None = None
    policy: dict | None = None
    problems: list[str] = field(default_factory=list)  # facts that could not be verified
    review_flags: list[str] = field(default_factory=list)  # priced, but needs a careful look
    member: Member | None = None
    hospital_id: str | None = None


def parse_date(text: str | None) -> date | None:
    found = PRINTED_DATE.search(text or "")
    if not found:
        return None
    try:
        return datetime.strptime("-".join(found.groups()), "%d-%b-%Y").date()
    except ValueError:
        return None


def effective(item: ExtractedField) -> str | None:
    """The value to rely on: a person's correction, or a value corroborated by OCR."""
    if item.corrected_by is not None:
        return item.corrected_value
    return item.value if item.status == FieldStatus.AUTO else None


def is_room_linked(name: str, hospital: dict, has_icu: bool, reference: Reference) -> bool:
    """Whether the hospital prices this service by room category (differential billing)."""
    wanted = engine.normalise(name)
    for rate_card, services in reference.room_linked.items():
        if wanted in {engine.normalise(s) for s in services}:
            if has_icu and wanted == "admission assessment":
                return False  # assessed in intensive care, not at the ward rate
            return len(set(hospital[rate_card].values())) > 1
    return False


def estimate_category(name: str, reference: Reference) -> tuple[str | None, bool]:
    """Category and room-linkage of a pre-authorisation estimate row, from its wording."""
    wanted = engine.normalise(name)
    linked = wanted.endswith(ROOM_LINKED_SUFFIX)
    base = wanted.removesuffix(ROOM_LINKED_SUFFIX).strip()
    if base in reference.bill_sections:
        return reference.bill_sections[base], linked
    if wanted.endswith("ward bed and nursing"):
        return "room", False
    if wanted.startswith("icu bed"):
        return "icu", False
    if wanted in reference.non_payables:
        return LIST_CATEGORY[reference.non_payables[wanted][0]], False
    return None, False


def ped_clues(text: str | None, reference: Reference) -> list[engine.PEDClue]:
    """Medicines in the admission note that point to a long-standing condition, when the
    note also gives a dated earlier prescription. A clue for a person to check, not proof."""
    if not text:
        return []
    dated = RX_DATE.search(text)
    on = parse_date(dated.group(1)) if dated else None
    if on is None:
        return []
    words = f" {engine.normalise(text)} "
    codes = []
    for medicine in reference.medicines:
        names = [medicine["generic"], *medicine["brands"]]
        if any(f" {engine.normalise(name)} " in words for name in names):
            if medicine["icd10"] not in codes:
                codes.append(medicine["icd10"])
    return [engine.PEDClue(code, on, text) for code in codes]


class _Fields:
    """Read values of a case's documents, newest document first, by document type."""

    def __init__(self, documents: list[Document]):
        self.values: dict[tuple[str, str], str] = {}
        for document in documents:  # oldest first, so newer documents overwrite
            for item in document.fields:
                key = (document.doc_type or "", item.name)
                value = effective(item)
                if value is not None:
                    self.values[key] = value

    def get(self, name: str, *doc_types: str) -> str | None:
        for doc_type in doc_types:
            if (doc_type, name) in self.values:
                return self.values[(doc_type, name)]
        return None


def build(session: Session, submission: Submission, reference: Reference) -> Facts:
    facts = Facts()
    problems = facts.problems
    pre_auth = submission.stage == Stage.PRE_AUTH
    earlier = session.scalars(
        select(Submission)
        .where(Submission.case_id == submission.case_id)
        .where(Submission.received_at <= submission.received_at)
        .order_by(Submission.received_at)
    ).all()
    misplaced = [
        d for d in submission.documents if document_stages.wrong_stage(d.doc_type, submission.stage)
    ]
    if misplaced:
        problems.append("wrong_stage_documents")
    documents = [
        d
        for s in earlier
        for d in s.documents
        if not document_stages.wrong_stage(d.doc_type, s.stage)
    ]
    fields = _Fields(documents)
    own = _Fields([d for d in submission.documents if d not in misplaced])
    primary = ("pre_auth_form",) if pre_auth else ("discharge_summary", "final_bill")
    bill_type = "pre_auth_form" if pre_auth else "final_bill"

    def need(name: str, *doc_types: str) -> str | None:
        value = fields.get(name, *doc_types)
        if value is None:
            problems.append(name)
        return value

    # Who is insured, from the insurer's record.
    member_id = need("member_id", *primary, "pre_auth_form")
    facts.member = member = session.get(Member, member_id.strip()) if member_id else None
    if member_id and member is None:
        problems.append("member_not_found")
    policy_row = session.get(Policy, member.policy_id) if member else None
    if policy_row is not None and policy_row.rules_verified_at is None:
        problems.append("policy_rules_not_confirmed")
    facts.policy = policy = policy_row.rules if policy_row else None

    mismatches = []
    if member:
        printed = {
            "patient name": (member.name, "patient_name"),
            "policy number": (member.policy_number, "policy_number"),
        }
        for label, (expected, name) in printed.items():
            seen = [fields.get(name, t) for t in {"pre_auth_form", *primary}]
            seen = [value for value in seen if value is not None]
            if not seen:
                problems.append(name)
            elif any(engine.normalise(value) != engine.normalise(expected) for value in seen):
                mismatches.append(f"Request {label} differs from the member schedule.")

    # Where, when and what.
    hospital = None
    hospital_name = need("hospital_name", bill_type, *primary, *HOSPITAL_DOCUMENTS)
    if hospital_name:
        wanted = engine.normalise(hospital_name)
        hospital = next(
            (h for h in reference.hospitals.values() if engine.normalise(h["name"]) == wanted),
            None,
        )
        if hospital is None:
            problems.append("hospital_not_in_directory")
        else:
            facts.hospital_id = hospital["hospital_id"]

    if pre_auth:
        admission = parse_date(need("admission_at", "pre_auth_form"))
    else:
        admission = parse_date(
            fields.get("admission_at", "discharge_summary")
            or fields.get("admission_date", "final_bill")
            or need("admission_at", "pre_auth_form")
        )
    if admission is None and "admission_at" not in problems:
        problems.append("admission_at")

    room = (need("room_category", bill_type) or "").strip().casefold()
    if room and room not in reference.room_order:
        problems.append("room_category")

    code = ICD10.search(need("icd10", *primary, "pre_auth_form") or "")
    diagnosis = code.group(1) if code else None
    if diagnosis is None and "icd10" not in problems:
        problems.append("icd10")

    printed_procedure = need("procedure_code", *primary, "pre_auth_form") or ""
    procedure = next(
        (
            word
            for word in re.findall(r"[A-Z]{2,6}", printed_procedure)
            if word in reference.procedures
        ),
        None,
    )
    if printed_procedure and procedure is None:
        problems.append("procedure_code")

    # Printed as "No" or "Yes - same day".
    accident_text = (engine.normalise(need("accident", "pre_auth_form") or "").split() or [""])[0]
    if accident_text and accident_text not in {"yes", "no"}:
        problems.append("accident")

    eyes = 0
    sub_limit = policy["sub_limits"]["procedures"].get(procedure) if policy and procedure else None
    if sub_limit and sub_limit["basis"] == "per_eye":
        count = re.search(r"\d+", need("eyes_treated", *primary, "pre_auth_form") or "")
        eyes = int(count.group()) if count else 0
        if count is None and "eyes_treated" not in problems:
            problems.append("eyes_treated")

    # The charges: only when every page was read and every proposed row was corroborated.
    reading = (submission.summary or {}).get("reading") or {}
    pages = reading.get("page_results", [])
    read_cleanly = (
        bool(pages)
        and not any(page["issues"] for page in pages)
        and not (submission.summary or {}).get("pages_not_attempted")
        and not (submission.summary or {}).get("unreadable_documents")
    )
    bill_documents = [d for d in submission.documents if d.doc_type == bill_type]
    rows = session.scalars(
        select(BillLine)
        .where(BillLine.submission_id == submission.id)
        .where(BillLine.document_id.in_([d.id for d in bill_documents]))
        .order_by(BillLine.line_ref)
    ).all()
    total_text = own.get("estimated_total_inr" if pre_auth else "stated_total_inr", bill_type)
    stated_total = None
    if total_text and re.fullmatch(r"[\d,]+(\.\d{1,2})?", total_text.strip()):
        stated_total = engine.money(total_text.strip().replace(",", ""))
    lines = []
    if not read_cleanly or len(bill_documents) != 1 or not rows:
        problems.append("bill_lines")
    elif stated_total is None:
        problems.append("bill_total")
    elif hospital is not None:
        has_icu = any(row.category == "icu" for row in rows)
        for row in rows:
            if pre_auth:
                category, linked = estimate_category(row.particulars, reference)
                on = admission
            else:
                category = row.category
                linked = is_room_linked(row.particulars, hospital, has_icu, reference)
                on = row.service_date
            if category is None or on is None or row.quantity != int(row.quantity):
                problems.append(f"bill_line_{row.line_ref}")
                continue
            lines.append(
                engine.BillLine(
                    id=row.line_ref,
                    service_date=on,
                    category=category,
                    particulars=row.particulars,
                    quantity=int(row.quantity),
                    rate_inr=paise_to_inr(row.rate_paise),
                    billed_amount=paise_to_inr(row.amount_paise),
                    room_sensitive=linked,
                )
            )

    # The admission note is where an undisclosed long-standing illness would show.
    medications = fields.get("home_medications", "admission_note")
    if medications is None:
        facts.review_flags.append("CLINICAL_NOTE_UNVERIFIED")

    if problems or member is None or policy is None or hospital is None:
        return facts
    used = Decimal(member.used_paise) / 100
    facts.claim = engine.Claim(
        stage=submission.stage.value,
        admission=admission,
        cover=engine.Cover(
            continuous_from=member.continuous_since,
            valid_from=member.valid_from,
            valid_through=member.valid_through,
            age_at_enrolment=member.age_at_enrolment,
            used_inr=engine.money(used),
            declared_ped=tuple(member.declared_ped),
        ),
        hospital_id=hospital["hospital_id"],
        hospital_in_network=hospital["network"],
        room_category=room,
        room_rates=hospital["rooms"],
        room_order=reference.room_order,
        diagnosis_code=diagnosis,
        procedure_code=procedure,
        procedure_diagnoses=tuple(reference.procedures[procedure]["diagnoses"]),
        lines=tuple(lines),
        stated_total=stated_total,
        document_types=frozenset(d.doc_type for d in submission.documents if d.doc_type),
        accident=accident_text == "yes",
        exclusion_codes=tuple(reference.procedures[procedure]["exclusion_codes"]),
        related_ped=(
            (diagnosis,)
            if any(
                engine._code_matches(diagnosis, [declared])
                or engine._code_matches(declared, [diagnosis])
                for declared in member.declared_ped
            )
            else ()
        ),
        ped_clues=tuple(ped_clues(medications, reference)),
        identity_mismatches=tuple(mismatches),
        eyes_treated=eyes,
        package_inr=(
            engine.money(package)
            if (package := reference.package_inr(hospital["hospital_id"], procedure)) is not None
            else None
        ),
    )
    return facts
