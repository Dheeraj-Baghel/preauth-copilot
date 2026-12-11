"""Shapes of API requests and responses. Rupee amounts travel as decimal strings
("115000.00") so no precision is lost in JSON."""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from .models import (
    CheckStatus,
    DecisionAction,
    FieldStatus,
    Lane,
    Role,
    Stage,
    SubmissionStatus,
)

Money = Annotated[Decimal, Field(ge=0, max_digits=14, decimal_places=2)]


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class UserOut(Out):
    id: uuid.UUID
    email: str
    name: str
    role: Role


class PolicyOut(Out):
    id: str
    insurer: str
    product: str
    rules_verified_at: datetime | None


class PolicyDetail(PolicyOut):
    rules: dict


class FieldOut(Out):
    id: uuid.UUID
    name: str
    value: str | None
    page: int | None
    bbox: list | None
    confidence: float | None
    status: FieldStatus
    corrected_value: str | None


class FieldCorrection(BaseModel):
    value: str = Field(min_length=1, max_length=500)


class DocumentOut(Out):
    id: uuid.UUID
    filename: str
    content_type: str
    size_bytes: int
    sha256: str
    doc_type: str | None
    page_count: int | None
    created_at: datetime


class DocumentDetail(DocumentOut):
    fields: list[FieldOut]


class BillLineOut(Out):
    id: uuid.UUID
    document_id: uuid.UUID
    page: int | None
    line_ref: str
    service_date: date | None
    category: str | None
    particulars: str
    quantity: float | None
    rate_inr: Decimal | None
    amount_inr: Decimal
    bbox: list | None
    confidence: float | None


class CheckOut(Out):
    id: uuid.UUID
    gate: int
    code: str
    status: CheckStatus
    detail: str | None
    policy_clause: str | None
    evidence: dict | None


class DeductionOut(Out):
    id: uuid.UUID
    code: str
    amount_inr: Decimal
    bill_line_refs: list | None
    policy_clause: str | None
    calculation: str | None
    evidence: dict | None


class DecisionOut(Out):
    id: uuid.UUID
    submission_id: uuid.UUID
    action: DecisionAction
    approved_amount_inr: Decimal | None
    note: str | None
    decided_by: uuid.UUID
    created_at: datetime


class DecisionIn(BaseModel):
    action: DecisionAction
    approved_amount_inr: Money | None = None
    note: str | None = Field(default=None, max_length=4000)

    @model_validator(mode="after")
    def consistent(self) -> Self:
        if self.action is DecisionAction.APPROVE:
            if self.approved_amount_inr is None:
                raise ValueError("approved_amount_inr is required to approve")
        else:
            if self.approved_amount_inr is not None:
                raise ValueError("approved_amount_inr is only allowed when approving")
            if not (self.note or "").strip():
                raise ValueError("a note is required for a query or a referral")
        return self


class SubmissionOut(Out):
    id: uuid.UUID
    case_id: uuid.UUID
    stage: Stage
    status: SubmissionStatus
    received_at: datetime
    deadline_at: datetime
    lane: Lane | None
    recommended_amount_inr: Decimal | None
    processed_at: datetime | None


class SubmissionDetail(SubmissionOut):
    summary: dict | None
    documents: list[DocumentDetail]
    bill_lines: list[BillLineOut]
    checks: list[CheckOut]
    deductions: list[DeductionOut]
    decisions: list[DecisionOut]


class InboxItem(SubmissionOut):
    case_ref: str
    case_closed_at: datetime | None
    patient_name: str | None
    hospital_id: str | None
    policy_id: str | None
    document_count: int
    seconds_to_deadline: int
    reasons: list[str]
    unconfirmed_facts: list[str]


class Inbox(BaseModel):
    total: int
    items: list[InboxItem]


class CaseOut(Out):
    id: uuid.UUID
    ref: str
    policy_id: str | None
    policy_number: str | None
    member_id: str | None
    patient_name: str | None
    hospital_id: str | None
    created_at: datetime
    closed_at: datetime | None
    submissions: list[SubmissionDetail]


class AuditEventOut(Out):
    id: int
    at: datetime
    actor_id: uuid.UUID | None
    action: str
    entity_type: str
    entity_id: str
    detail: dict | None


class Metrics(BaseModel):
    open: int
    open_by_lane: dict[str, int]
    open_past_deadline: int
    decided: int
    decided_within_deadline: int
    approvals: int
    approvals_at_recommended_amount: int
    median_minutes_to_recommendation: float | None
    median_minutes_to_decision: float | None
    values_read: int
    values_confirmed_by_both_readers: int
    values_corrected_by_reviewer: int
    model_calls: int
    model_calls_failed: int
    model_answers_reused: int
    median_model_seconds: float | None
    model_prompt_tokens: int
    model_output_tokens: int


class SignInOptions(BaseModel):
    mode: str  # "dev", "demo" or "token"


class DemoSignIn(BaseModel):
    email: str = Field(min_length=1, max_length=254)
    password: str = Field(min_length=1, max_length=256)


class DemoSession(BaseModel):
    token: str
    expires_at: datetime
    user: UserOut
