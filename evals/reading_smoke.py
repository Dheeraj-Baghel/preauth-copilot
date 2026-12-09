"""Live smoke test: only these bundled synthetic files are ever sent to the model."""

import json
from collections import Counter
from decimal import Decimal
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from fastapi.testclient import TestClient

from alembic import command
from preauth_backend.cli import alembic_config
from preauth_backend.config import REPO_ROOT, get_settings
from preauth_backend.db import get_session_factory
from preauth_backend.main import app
from preauth_backend.reading import tokens
from preauth_backend.seed import seed_users
from preauth_backend.storage import get_storage
from preauth_backend.worker import run_once

USER = {"X-Dev-User": "officer@example.test"}
CASES = [
    (
        "PA-001",
        "pre_auth/cashless_request.pdf",
        None,
        ("patient_name", "policy_number", "member_id"),
    ),
    ("PA-027", "discharge/final_bill.pdf", None, ("stated_total_inr",)),
    (
        "PA-005",
        "pre_auth/admission_note.pdf",
        "degraded/pre_auth__admission_note__p01.jpg",
        ("patient_name", "member_id", "assessment"),
    ),
]


def row_key(particulars, quantity, rate, amount):
    return (
        tuple(tokens(particulars)),
        Decimal(str(quantity)),
        Decimal(str(rate)),
        Decimal(str(amount)),
    )


def measure(submission, truth, document, names):
    expected = truth["documents"][document]["fields"]
    observed = {f["name"]: f for f in submission["documents"][0]["fields"] if f["status"] == "AUTO"}
    fields = sum(
        name in observed and tokens(observed[name]["value"]) == tokens(expected[name]["printed"])
        for name in names
    )
    result = {"selected_fields_grounded_and_correct": fields, "selected_fields_tested": len(names)}
    if document == "discharge/final_bill.pdf":
        target = Counter(
            row_key(r["particulars"], r["quantity"], r["rate_inr"], r["amount_inr"])
            for r in truth["bill"]["lines"]
        )
        found = Counter(
            row_key(r["particulars"], r["quantity"], r["rate_inr"], r["amount_inr"])
            for r in submission["bill_lines"]
        )
        result.update(
            bill_rows_correct=sum((target & found).values()),
            bill_rows_expected=target.total(),
            bill_rows_grounded=found.total(),
        )
    return result


def main():
    settings = get_settings()
    if not settings.synthetic_vision_enabled or not settings.gemini_api_key:
        raise SystemExit(
            "Set SYNTHETIC_VISION_ENABLED=true and configure the Gemini key to run this eval."
        )
    samples = REPO_ROOT / "data" / "samples"
    with TemporaryDirectory() as directory:
        settings.environment = "test"
        settings.auth_mode = "dev"
        settings.database_url = f"sqlite:///{directory}/smoke.db"
        settings.storage_dir = Path(directory) / "storage"
        command.upgrade(alembic_config(settings.database_url), "head")
        factory = get_session_factory()
        with factory() as db:
            seed_users(db)
            db.commit()
        with TestClient(app) as client:
            for case_id, document, image, names in CASES:
                root = samples / case_id
                path = root / (image or document)
                truth = json.loads((root / "truth.json").read_text())
                stage = "DISCHARGE" if document.startswith("discharge/") else "PRE_AUTH"
                start = monotonic()
                upload = client.post(
                    "/cases", data={"stage": stage}, files={"files": (path.name, path.read_bytes())}
                )
                upload.raise_for_status()
                assert run_once(factory, get_storage(), "smoke")
                response = client.get("/cases/" + upload.json()["id"], headers=USER)
                response.raise_for_status()
                submission = response.json()["submissions"][0]
                summary = submission["summary"]["reading"]
                issues = {reason for page in summary["page_results"] for reason in page["issues"]}
                print(
                    json.dumps(
                        {
                            "case": case_id,
                            "file": path.name,
                            "model": settings.gemini_model,
                            "seconds": round(monotonic() - start, 2),
                            "issues": sorted(issues),
                            "grounded_fields": summary["grounded_fields"],
                            "fields_needing_review": summary["fields_need_review"],
                            "bill_reconciliation": summary["bill_reconciliation"]["status"],
                            **measure(submission, truth, document, names),
                        }
                    ),
                    flush=True,
                )
                if issues & {"gemini_http_401", "gemini_http_403", "gemini_http_429"}:
                    break


if __name__ == "__main__":
    main()
