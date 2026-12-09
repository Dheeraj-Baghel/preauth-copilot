"""Read and verify one submission, without holding a database transaction during OCR."""

import re
from dataclasses import dataclass, field
from decimal import Decimal, InvalidOperation
from uuid import UUID

from sqlalchemy import delete
from sqlalchemy.orm import Session

from . import reading
from .config import Settings
from .models import (
    BillLine,
    Document,
    ExtractedField,
    FieldStatus,
    ModelCall,
    Stage,
    inr_to_paise,
)

TOTAL_LABELS = {
    "stated_total_inr": "grand total",
    "estimated_total_inr": "total estimated cost",
}


@dataclass
class Result:
    document_id: UUID
    page_number: int
    width_px: int | None
    height_px: int | None
    doc_type: str | None = None
    fields: list[ExtractedField] = field(default_factory=list)
    bill_lines: list[BillLine] = field(default_factory=list)
    issues: list[str] = field(default_factory=list)
    proposed_rows: int = 0
    headings: list[tuple[int, str]] = field(default_factory=list)  # (top y, category)
    calls: list[reading.ModelCall] = field(default_factory=list)

    def metadata(self) -> dict:
        return {
            "document_id": str(self.document_id),
            "page": self.page_number,
            "width_px": self.width_px,
            "height_px": self.height_px,
            "doc_type": self.doc_type,
            "issues": self.issues,
            "fields": len(self.fields),
            "confirmed_fields": sum(f.status == FieldStatus.AUTO for f in self.fields),
            # How the model answered: "ok", "saved_answer", or why it could not.
            "model": self.calls[-1].outcome if self.calls else None,
            "grounded_bill_rows": len(self.bill_lines),
            "proposed_bill_rows": self.proposed_rows,
        }


def read_page(
    document: Document,
    data: bytes,
    number: int,
    settings: Settings,
    blocked: str | None,
    sections: dict[str, str] | None = None,
) -> Result:
    result = Result(document.id, number, None, None)
    try:
        image, mime = reading.render(data, document.content_type, number)
    except reading.ReadError as exc:
        result.issues.append(str(exc))
        return result
    try:
        ocr = reading.ocr_page(image)
        result.width_px, result.height_px = ocr.width, ocr.height
    except reading.ReadError as exc:
        result.issues.append(str(exc))
        ocr = reading.OCR(0, 0, [])
    if blocked:
        result.issues.append(blocked)
        return result
    try:
        candidate = reading.vision(image, mime, settings, data, number, result.calls)
    except reading.ReadError as exc:
        result.issues.append(str(exc))
        return result
    result.doc_type = candidate.doc_type
    field_names = set()
    for item in candidate.fields:
        if item.value is None:
            continue  # not printed on this page; nothing for a person to review
        if item.name in field_names:
            result.issues.append("duplicate_proposed_field")
            continue
        field_names.add(item.name)
        status, bbox, confidence = reading.field_evidence(ocr, item)
        label = TOTAL_LABELS.get(item.name)
        # A total counts only if the printed line it sits on says it is the total.
        if (
            label
            and status == FieldStatus.AUTO
            and not reading.on_line_with(ocr, item.value, label)
        ):
            status = FieldStatus.NEEDS_REVIEW
        result.fields.append(
            ExtractedField(
                document_id=document.id,
                name=item.name,
                value=item.value,
                page=number,
                bbox=bbox,
                confidence=confidence,
                status=status,
            )
        )
    result.proposed_rows = len(candidate.bill_rows)
    if result.proposed_rows and candidate.doc_type not in {"final_bill", "pre_auth_form"}:
        result.issues.append("unexpected_bill_rows")
        return result
    result.headings = reading.headings(ocr, sections or {})
    used: set[int] = set()
    for row in candidate.bill_rows:
        found = reading.row_evidence(ocr, row, used)
        if not found:
            continue
        used.add(found.line)
        result.bill_lines.append(
            BillLine(
                submission_id=document.submission_id,
                document_id=document.id,
                page=number,
                line_ref=(row.ref or "").strip().upper(),
                service_date=found.service_date,
                particulars=row.particulars,
                quantity=float(row.quantity),
                rate_paise=inr_to_paise(Decimal(row.rate_inr)),
                amount_paise=inr_to_paise(Decimal(row.amount_inr)),
                bbox=reading.box(found.words),
                confidence=reading.confidence(found.words),
            )
        )
    if len(result.bill_lines) < result.proposed_rows:
        result.issues.append("bill_rows_need_review")
    return result


def assign_sections(pages: list[Result]) -> None:
    """Give each bill row the section heading printed above it. A section can run on
    to the next page, so the last heading carries over."""
    current = None
    for page in pages:
        marks = [(y, 0, category) for y, category in page.headings]
        marks += [(line.bbox[1], 1, line) for line in page.bill_lines]
        for _, is_row, item in sorted(marks, key=lambda mark: mark[:2]):
            if is_row:
                item.category = current
            else:
                current = item


def summarize(results: list[Result], stage: Stage) -> dict:
    is_estimate = stage == Stage.PRE_AUTH
    target_type = "pre_auth_form" if is_estimate else "final_bill"
    target_field = "estimated_total_inr" if is_estimate else "stated_total_inr"
    document_ids = {page.document_id for page in results if page.doc_type == target_type}
    bill_pages = [page for page in results if page.document_id in document_ids]
    totals = []
    for page in bill_pages:
        for item in page.fields:
            if item.name == target_field and item.status == FieldStatus.AUTO:
                value = item.value.replace(",", "")
                if not re.fullmatch(r"\d{1,12}(\.\d{1,2})?", value):
                    continue
                try:
                    amount = inr_to_paise(Decimal(value))
                except (InvalidOperation, ValueError, OverflowError):
                    continue
                if amount >= 0:
                    totals.append(amount)
    lines = [line for page in bill_pages for line in page.bill_lines]
    subtotal = sum(line.amount_paise for line in lines)
    # Any skipped/unreadable page could hide an unaccounted line. Do not show a pass.
    complete = (
        bool(lines)
        and len(document_ids) == 1
        and len(totals) == 1
        and all(page.doc_type == target_type for page in bill_pages)
        and not any(page.issues for page in results)
    )
    status = "unverified"
    if complete:
        status = "matches" if totals[0] == subtotal else "mismatch"
    return {
        "page_results": [page.metadata() for page in results],
        "grounded_fields": sum(f.status == FieldStatus.AUTO for p in results for f in p.fields),
        "fields_need_review": sum(f.status != FieldStatus.AUTO for p in results for f in p.fields),
        "bill_reconciliation": {
            "kind": "estimate" if is_estimate else "final_bill",
            "status": status,
            "grounded_line_sum_paise": subtotal,
            "stated_total_paise": totals[0] if len(totals) == 1 else None,
        },
    }


def persist(session: Session, documents: list[Document], results: list[Result]) -> None:
    by_document = {document.id: [] for document in documents}
    for result in results:
        by_document[result.document_id].append(result)
    for document in documents:
        pages = by_document[document.id]
        types = {page.doc_type for page in pages if page.doc_type not in (None, "other")}
        document.doc_type = next(iter(types)) if len(types) == 1 else None
        corrected = {(f.page, f.name) for f in document.fields if f.corrected_by is not None}
        session.execute(
            delete(ExtractedField).where(
                ExtractedField.document_id == document.id,
                ExtractedField.corrected_by.is_(None),
            )
        )
        session.execute(delete(BillLine).where(BillLine.document_id == document.id))
        for page in pages:
            session.add_all(f for f in page.fields if (f.page, f.name) not in corrected)
        if document.doc_type == "final_bill":
            assign_sections(pages)
    lines = [line for page in results for line in page.bill_lines]
    printed = [line.line_ref for line in lines]
    usable = len(set(printed)) == len(printed) and all(
        re.fullmatch(r"[A-Z]{1,2}\d{1,3}", ref) for ref in printed
    )
    for index, line in enumerate(lines, start=1):
        if not usable:  # printed references missing or repeated: number the rows ourselves
            line.line_ref = f"R{index:04d}"
        session.add(line)
    for page in results:
        for call in page.calls:
            session.add(
                ModelCall(
                    submission_id=documents[0].submission_id,
                    document_id=page.document_id,
                    page=page.page_number,
                    model=call.model,
                    outcome=call.outcome,
                    seconds=call.seconds,
                    prompt_tokens=call.prompt_tokens,
                    output_tokens=call.output_tokens,
                )
            )
    session.flush()
    for document in documents:  # the lists loaded above are now out of date
        session.expire(document, ["fields"])
