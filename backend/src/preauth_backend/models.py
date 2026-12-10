"""Database tables.

Conventions:
- Money is stored as whole paise (integers), never floats, so rupee amounts are exact.
- Times are stored in UTC and always carry a timezone in Python.
- Status-like columns are plain strings holding the enum value, which keeps migrations simple.
"""

import enum
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import (
    JSON,
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    String,
    Text,
    TypeDecorator,
    Uuid,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def utcnow() -> datetime:
    return datetime.now(UTC)


def paise_to_inr(paise: int | None) -> Decimal | None:
    return None if paise is None else (Decimal(paise) / 100).quantize(Decimal("0.01"))


def inr_to_paise(amount: Decimal) -> int:
    paise = amount * 100
    if paise != paise.to_integral_value():
        raise ValueError("amount has more than two decimal places")
    return int(paise)


class UTCDateTime(TypeDecorator):
    """Timezone-aware UTC datetimes on every database (SQLite drops the timezone)."""

    impl = DateTime(timezone=True)
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("naive datetime; pass a timezone-aware value")
        return value.astimezone(UTC)

    def process_result_value(self, value, dialect):
        if value is not None and value.tzinfo is None:
            return value.replace(tzinfo=UTC)
        return value


def _enum(cls: type[enum.Enum]) -> Enum:
    return Enum(cls, native_enum=False, length=40, values_callable=lambda e: [m.value for m in e])


class Role(enum.StrEnum):
    HOSPITAL_DESK = "HOSPITAL_DESK"
    MEDICAL_OFFICER = "MEDICAL_OFFICER"
    SUPERVISOR = "SUPERVISOR"
    ADMIN = "ADMIN"


class Stage(enum.StrEnum):
    PRE_AUTH = "PRE_AUTH"
    DISCHARGE = "DISCHARGE"


class SubmissionStatus(enum.StrEnum):
    RECEIVED = "RECEIVED"
    PROCESSING = "PROCESSING"
    READY_FOR_REVIEW = "READY_FOR_REVIEW"
    QUERY_RAISED = "QUERY_RAISED"
    APPROVED = "APPROVED"
    REFERRED = "REFERRED"  # sent to the Claims Review Committee; the app never rejects
    FAILED = "FAILED"  # processing failed; needs manual handling


class Lane(enum.StrEnum):
    GREEN = "GREEN"
    AMBER = "AMBER"
    RED = "RED"


class DecisionAction(enum.StrEnum):
    APPROVE = "APPROVE"
    QUERY = "QUERY"
    REFER_TO_CLAIMS_REVIEW = "REFER_TO_CLAIMS_REVIEW"


class FieldStatus(enum.StrEnum):
    AUTO = "AUTO"
    NEEDS_REVIEW = "NEEDS_REVIEW"
    UNREADABLE = "UNREADABLE"


class CheckStatus(enum.StrEnum):
    PASS = "PASS"
    FLAG = "FLAG"


class JobStatus(enum.StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    DONE = "DONE"
    FAILED = "FAILED"


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(120))
    role: Mapped[Role] = mapped_column(_enum(Role))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Policy(Base):
    """A policy product. `rules` is the structured form of the wording, with clause numbers."""

    __tablename__ = "policies"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    insurer: Mapped[str] = mapped_column(String(160))
    product: Mapped[str] = mapped_column(String(160))
    rules: Mapped[dict] = mapped_column(JSON)
    wording_path: Mapped[str | None] = mapped_column(String(300))
    # Rules are only used for decisions once a person has confirmed them.
    rules_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    rules_verified_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class Member(Base):
    """The insurer's own record of an insured person. Cover facts come from here,
    never from what a hospital writes on a form."""

    __tablename__ = "members"

    member_id: Mapped[str] = mapped_column(String(60), primary_key=True)
    policy_id: Mapped[str] = mapped_column(ForeignKey("policies.id"))
    policy_number: Mapped[str] = mapped_column(String(60))
    name: Mapped[str] = mapped_column(String(160))
    birth_date: Mapped[date] = mapped_column(Date)
    continuous_since: Mapped[date] = mapped_column(Date)
    valid_from: Mapped[date] = mapped_column(Date)
    valid_through: Mapped[date] = mapped_column(Date)
    age_at_enrolment: Mapped[int] = mapped_column(Integer)
    used_paise: Mapped[int] = mapped_column(BigInteger, default=0)
    declared_ped: Mapped[list] = mapped_column(JSON, default=list)  # ICD-10 codes


class Case(Base):
    """One hospital admission. It collects a pre-authorisation and later a discharge request."""

    __tablename__ = "cases"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    ref: Mapped[str] = mapped_column(String(20), unique=True)
    policy_id: Mapped[str | None] = mapped_column(ForeignKey("policies.id"))
    policy_number: Mapped[str | None] = mapped_column(String(60))
    member_id: Mapped[str | None] = mapped_column(String(60))
    patient_name: Mapped[str | None] = mapped_column(String(160))
    hospital_id: Mapped[str | None] = mapped_column(String(40))
    created_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    closed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    removed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)

    submissions: Mapped[list["Submission"]] = relationship(
        back_populates="case", order_by="Submission.received_at"
    )


class Submission(Base):
    """One request from the hospital at one stage. This is the unit a reviewer works on."""

    __tablename__ = "submissions"
    __table_args__ = (Index("ix_submissions_status_deadline", "status", "deadline_at"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    case_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("cases.id"), index=True)
    stage: Mapped[Stage] = mapped_column(_enum(Stage))
    status: Mapped[SubmissionStatus] = mapped_column(
        _enum(SubmissionStatus), default=SubmissionStatus.RECEIVED
    )
    # The deadline runs from receipt and is not moved by a query to the hospital.
    received_at: Mapped[datetime] = mapped_column(UTCDateTime)
    deadline_at: Mapped[datetime] = mapped_column(UTCDateTime)
    lane: Mapped[Lane | None] = mapped_column(_enum(Lane))
    recommended_paise: Mapped[int | None] = mapped_column(BigInteger)
    summary: Mapped[dict | None] = mapped_column(JSON)
    processed_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    case: Mapped[Case] = relationship(back_populates="submissions")
    documents: Mapped[list["Document"]] = relationship(
        back_populates="submission", order_by="Document.created_at"
    )
    bill_lines: Mapped[list["BillLine"]] = relationship(order_by="BillLine.line_ref")
    checks: Mapped[list["CheckResult"]] = relationship(order_by="CheckResult.gate")
    deductions: Mapped[list["Deduction"]] = relationship()
    decisions: Mapped[list["Decision"]] = relationship(order_by="Decision.created_at")

    @property
    def recommended_amount_inr(self) -> Decimal | None:
        return paise_to_inr(self.recommended_paise)


class Document(Base):
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    filename: Mapped[str] = mapped_column(String(160))
    content_type: Mapped[str] = mapped_column(String(40))
    size_bytes: Mapped[int] = mapped_column(Integer)
    sha256: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(200))
    doc_type: Mapped[str | None] = mapped_column(String(40))  # set by page classification
    page_count: Mapped[int | None] = mapped_column(Integer)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    submission: Mapped[Submission] = relationship(back_populates="documents")
    fields: Mapped[list["ExtractedField"]] = relationship(order_by="ExtractedField.name")


class ExtractedField(Base):
    """A value read from a document, with where it was found and how sure the reader is."""

    __tablename__ = "extracted_fields"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id"), index=True)
    name: Mapped[str] = mapped_column(String(80))
    value: Mapped[str | None] = mapped_column(Text)
    page: Mapped[int | None] = mapped_column(Integer)
    bbox: Mapped[list | None] = mapped_column(JSON)  # [x1, y1, x2, y2] in page pixels
    confidence: Mapped[float | None] = mapped_column(Float)
    status: Mapped[FieldStatus] = mapped_column(_enum(FieldStatus))
    corrected_value: Mapped[str | None] = mapped_column(Text)
    corrected_by: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))
    corrected_at: Mapped[datetime | None] = mapped_column(UTCDateTime)


class BillLine(Base):
    __tablename__ = "bill_lines"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id"))
    page: Mapped[int | None] = mapped_column(Integer)
    line_ref: Mapped[str] = mapped_column(String(20))
    service_date: Mapped[date | None] = mapped_column(Date)
    category: Mapped[str | None] = mapped_column(String(40))
    particulars: Mapped[str] = mapped_column(String(300))
    quantity: Mapped[float | None] = mapped_column(Float)
    rate_paise: Mapped[int | None] = mapped_column(BigInteger)
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    bbox: Mapped[list | None] = mapped_column(JSON)
    confidence: Mapped[float | None] = mapped_column(Float)

    @property
    def rate_inr(self) -> Decimal | None:
        return paise_to_inr(self.rate_paise)

    @property
    def amount_inr(self) -> Decimal:
        return paise_to_inr(self.amount_paise)


class CheckResult(Base):
    """The outcome of one rule in one of the four checks, with its evidence."""

    __tablename__ = "check_results"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    gate: Mapped[int] = mapped_column(Integer)  # 1 documents, 2 eligibility, 3 warnings, 4 money
    code: Mapped[str] = mapped_column(String(60))
    status: Mapped[CheckStatus] = mapped_column(_enum(CheckStatus))
    detail: Mapped[str | None] = mapped_column(Text)
    policy_clause: Mapped[str | None] = mapped_column(String(40))
    evidence: Mapped[dict | None] = mapped_column(JSON)


class Deduction(Base):
    __tablename__ = "deductions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    code: Mapped[str] = mapped_column(String(60))
    amount_paise: Mapped[int] = mapped_column(BigInteger)
    bill_line_refs: Mapped[list | None] = mapped_column(JSON)
    policy_clause: Mapped[str | None] = mapped_column(String(40))
    calculation: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict | None] = mapped_column(JSON)

    @property
    def amount_inr(self) -> Decimal:
        return paise_to_inr(self.amount_paise)


class Decision(Base):
    """What a person decided. Decisions are only ever added, never changed."""

    __tablename__ = "decisions"

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    action: Mapped[DecisionAction] = mapped_column(_enum(DecisionAction))
    approved_paise: Mapped[int | None] = mapped_column(BigInteger)
    note: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    @property
    def approved_amount_inr(self) -> Decimal | None:
        return paise_to_inr(self.approved_paise)


class StoredFile(Base):
    """An uploaded file kept in the database. Used where the host has no lasting disk."""

    __tablename__ = "stored_files"

    key: Mapped[str] = mapped_column(String(200), primary_key=True)
    data: Mapped[bytes] = mapped_column(LargeBinary)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class ModelCall(Base):
    """One call to the hosted model: which model, how long, what came back. No page
    content is stored here."""

    __tablename__ = "model_calls"

    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    submission_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("submissions.id"), index=True)
    document_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("documents.id"))
    page: Mapped[int] = mapped_column(Integer)
    model: Mapped[str] = mapped_column(String(80))
    outcome: Mapped[str] = mapped_column(String(60))
    seconds: Mapped[float] = mapped_column(Float)
    prompt_tokens: Mapped[int | None] = mapped_column(Integer)
    output_tokens: Mapped[int | None] = mapped_column(Integer)


class AuditEvent(Base):
    """Append-only record of who did what to which record."""

    __tablename__ = "audit_events"
    __table_args__ = (Index("ix_audit_entity", "entity_type", "entity_id"),)

    # A counting id, so events have one definite order.
    id: Mapped[int] = mapped_column(
        BigInteger().with_variant(Integer, "sqlite"), primary_key=True, autoincrement=True
    )
    at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    actor_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id"))  # None = system
    action: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(40))
    case_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("cases.id"), index=True)
    detail: Mapped[dict | None] = mapped_column(JSON)


class Job(Base):
    """A unit of background work. The table is the queue; a worker claims one row at a time."""

    __tablename__ = "jobs"
    __table_args__ = (Index("ix_jobs_status_run_after", "status", "run_after"),)

    id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True, default=uuid.uuid4)
    kind: Mapped[str] = mapped_column(String(60))
    payload: Mapped[dict] = mapped_column(JSON)
    status: Mapped[JobStatus] = mapped_column(_enum(JobStatus), default=JobStatus.QUEUED)
    attempts: Mapped[int] = mapped_column(Integer, default=0)
    max_attempts: Mapped[int] = mapped_column(Integer, default=3)
    run_after: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    locked_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
    locked_by: Mapped[str | None] = mapped_column(String(80))
    last_error: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(UTCDateTime)
