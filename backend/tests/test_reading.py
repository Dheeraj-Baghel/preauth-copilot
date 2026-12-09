import json
from urllib.error import HTTPError

import pytest
from pydantic import ValidationError

from preauth_backend import pipeline, reading
from preauth_backend.models import FieldStatus
from preauth_backend.worker import run_once
from tests.conftest import OFFICER, sample_files


def ocr(*lines: str, score: float = 98) -> reading.OCR:
    return reading.OCR(
        1000,
        1500,
        [
            [
                reading.Word(word, (i * 30, y * 20, i * 30 + 20, y * 20 + 10), score)
                for i, word in enumerate(line.split())
            ]
            for y, line in enumerate(lines)
        ],
    )


def candidate(total: str = "300.00") -> reading.PageCandidate:
    return reading.PageCandidate(
        doc_type="final_bill",
        fields=[
            reading.FieldCandidate(
                name="stated_total_inr", value=total, evidence=f"GRAND TOTAL {total}"
            )
        ],
        bill_rows=[
            reading.RowCandidate(
                particulars="Ward Fee",
                quantity="2",
                rate_inr="150.00",
                amount_inr="300.00",
                evidence="Ward Fee 2 150.00 300.00",
            )
        ],
    )


def test_tsv_retains_size_line_and_box():
    parsed = reading.parse_tsv(
        "level\tpage_num\tblock_num\tpar_num\tline_num\tword_num\tleft\ttop\twidth\t"
        "height\tconf\ttext\n"
        "1\t1\t0\t0\t0\t0\t0\t0\t100\t200\t-1\t\n"
        "5\t1\t1\t1\t1\t1\t5\t8\t20\t10\t97.4\tTotal\n"
        "5\t1\t1\t1\t1\t2\t26\t8\t10\t10\t92.3\t5.50\n"
    )
    assert (parsed.width, parsed.height) == (100, 200)
    words = reading.match(parsed, "Total 5.50")
    assert reading.box(words) == [5, 8, 36, 18]
    assert reading.confidence(words) == 0.923


def test_unreadable_invented_and_ambiguous_values_are_not_auto():
    one = ocr("Grand Total 15,000.00")
    duplicate = ocr("Grand Total 15,000.00", "Grand Total 15,000.00")
    item = reading.FieldCandidate(
        name="stated_total_inr", value="15000.00", evidence="Grand Total 15000.00"
    )
    assert reading.field_evidence(one, item)[0] == FieldStatus.AUTO
    assert reading.field_evidence(duplicate, item)[0] == FieldStatus.NEEDS_REVIEW
    assert (
        reading.field_evidence(ocr("Grand Total 15,000.00", score=60), item)[0]
        == FieldStatus.NEEDS_REVIEW
    )
    assert (
        reading.field_evidence(one, item.model_copy(update={"value": "150000.00"}))[0]
        == FieldStatus.NEEDS_REVIEW
    )
    assert (
        reading.field_evidence(one, item.model_copy(update={"value": None}))[0]
        == FieldStatus.UNREADABLE
    )


def test_row_needs_grounded_amount_and_exact_extension():
    bill = ocr("Ward Fee 2 150.00 300.00")
    row = candidate().bill_rows[0]
    assert reading.row_evidence(bill, row)
    assert reading.row_evidence(bill, row.model_copy(update={"amount_inr": "30.00"})) is None
    assert reading.row_evidence(ocr("Ward Fee 3 150.00 300.00"), row) is None
    wrong_extension = row.model_copy(
        update={"quantity": "3", "evidence": "Ward Fee 3 150.00 300.00"}
    )
    assert reading.row_evidence(ocr(wrong_extension.evidence), wrong_extension) is None


def test_indian_amount_and_no_silent_repair_of_malformed_grouping():
    row = reading.RowCandidate(
        particulars="Device",
        quantity="1",
        rate_inr="₹1,50,000.25",
        amount_inr="150,000.25",
        evidence="L01 Device 1 1,50,000.25 1,50,000.25",
    )
    assert row.amount_inr == "150000.25"
    assert reading.row_evidence(ocr("LO1 Device 1 1,50,000.25 150,000.25"), row)
    with pytest.raises(ValidationError):
        reading.RowCandidate.model_validate({**row.model_dump(), "amount_inr": "1,5,000.25"})


def test_value_directly_below_the_right_heading_gets_a_value_box():
    page = reading.OCR(
        1000,
        1500,
        [
            [
                reading.Word("Policy", (100, 10, 140, 20), 95),
                reading.Word("Number", (145, 10, 190, 20), 95),
                reading.Word("Patient", (400, 10, 450, 20), 95),
            ],
            [
                reading.Word("FXP-001", (100, 30, 200, 42), 95),
                reading.Word("Wrong-001", (400, 30, 470, 42), 95),
            ],
        ],
    )
    field = reading.FieldCandidate(
        name="policy_number", value="FXP-001", evidence="Policy Number FXP-001"
    )
    assert reading.field_evidence(page, field)[:2] == (FieldStatus.AUTO, [100, 30, 200, 42])
    wrong_column = field.model_copy(update={"value": "Wrong-001", "evidence": "Wrong-001"})
    assert reading.field_evidence(page, wrong_column)[0] == FieldStatus.NEEDS_REVIEW


def test_vision_http_error_exposes_only_status(monkeypatch, settings):
    settings.gemini_api_key = "test-key-not-real"

    def fail(request, **_):
        assert request.get_header("X-goog-api-key") == "test-key-not-real"
        assert "test-key-not-real" not in request.full_url
        assert (
            json.loads(request.data)["generationConfig"]["responseMimeType"] == "application/json"
        )
        raise HTTPError(request.full_url, 429, "sensitive response", None, None)

    monkeypatch.setattr(reading, "urlopen", fail)
    with pytest.raises(reading.ReadError, match="^gemini_http_429$"):
        reading.vision(b"demo", "image/png", settings)


@pytest.mark.parametrize(("total", "status"), [("300.00", "matches"), ("350.00", "mismatch")])
def test_worker_persists_evidence_and_reconciles(
    total,
    status,
    client,
    settings,
    session_factory,
    storage,
    new_case,
    monkeypatch,
):
    settings.synthetic_vision_enabled = True
    monkeypatch.setattr(pipeline, "get_settings", lambda: settings)
    monkeypatch.setattr(reading, "render", lambda *_: (b"demo", "image/png"))
    monkeypatch.setattr(
        reading, "ocr_page", lambda *_: ocr("Ward Fee 2 150.00 300.00", f"Grand Total {total}")
    )
    monkeypatch.setattr(reading, "vision", lambda *_: candidate(total))
    created = client.post("/cases", data={"stage": "DISCHARGE"}, files=sample_files("discharge", 1))
    assert created.status_code == 201
    case_id = created.json()["id"]
    assert run_once(session_factory, storage, "test-worker")
    submission = client.get(f"/cases/{case_id}", headers=OFFICER).json()["submissions"][0]
    assert submission["status"] == "READY_FOR_REVIEW"
    assert submission["summary"]["human_review_required"] is True
    assert submission["summary"]["reading"]["bill_reconciliation"]["status"] == status
    assert submission["bill_lines"][0]["amount_inr"] == "300.00"
    assert submission["documents"][0]["fields"][0]["page"] == 1
    assert submission["documents"][0]["fields"][0]["bbox"]
    assert submission["lane"] is None and not submission["decisions"]


def test_quota_error_leaves_manual_review_and_stops_hosted_calls(
    client,
    settings,
    session_factory,
    storage,
    new_case,
    monkeypatch,
):
    settings.synthetic_vision_enabled = True
    monkeypatch.setattr(pipeline, "get_settings", lambda: settings)
    monkeypatch.setattr(reading, "render", lambda *_: (b"demo", "image/png"))
    monkeypatch.setattr(reading, "ocr_page", lambda *_: ocr("Total 300.00"))
    attempts = []

    def fail(*_):
        attempts.append(1)
        raise reading.ReadError("gemini_http_429")

    monkeypatch.setattr(reading, "vision", fail)
    case = new_case()
    assert run_once(session_factory, storage, "test-worker")
    summary = client.get(f"/cases/{case['id']}").json()["submissions"][0]["summary"]
    assert len(attempts) == 1
    assert summary["human_review_required"] is True
    assert summary["reading"]["bill_reconciliation"]["status"] == "unverified"
