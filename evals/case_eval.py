"""End-to-end check on synthetic cases: upload the documents, read them with the hosted
model and OCR, run the four checks, and compare lane and amount with the answer key.

Run from backend/:
    SYNTHETIC_VISION_ENABLED=true uv run --locked python ../evals/case_eval.py PA-001 PA-007

Options:
  --degraded      use the photographed-looking page images instead of the clean PDFs
  --verbose       list every value that needed review
  --offline       never call the hosted model: use the saved answers committed in
                  evals/fixtures/model_answers (no key needed; this is what CI runs)
  --min-agree N   fail unless at least N stages match the answer key

The run always fails if any stage proposes an amount different from the answer key, or puts
a case in an easier lane than the answer key does. Being held for a person is allowed.
Live model answers are cached in backend/var/vision_cache, so a repeat run costs no quota.
Synthetic documents only.
"""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic

from fastapi.testclient import TestClient
from sqlalchemy import select

from alembic import command
from preauth_backend.cli import alembic_config
from preauth_backend.config import REPO_ROOT, get_settings
from preauth_backend.db import get_session_factory
from preauth_backend.main import app
from preauth_backend.models import Role, User
from preauth_backend.seed import seed_members, seed_policies, seed_users
from preauth_backend.storage import get_storage
from preauth_backend.worker import run_once

OFFICER = {"X-Dev-User": "officer@example.test"}
DESK = {"X-Dev-User": "desk@example.test"}
STOP = ("gemini_http_401", "gemini_http_403", "gemini_http_429")
LANES = ["GREEN", "AMBER", "RED"]
SAVED_ANSWERS_MODEL = "gemini-flash-lite-latest"  # the model the saved answers came from


def case_dir(case_id: str) -> Path:
    for root in (REPO_ROOT / "data" / "generated" / "cases", REPO_ROOT / "data" / "samples"):
        if (root / case_id / "truth.json").exists():
            return root / case_id
    raise SystemExit(f"No documents for {case_id}; run the generator or pick a sample case.")


def uploads(root: Path, truth: dict, stage: str, degraded: bool) -> list[Path]:
    """What the hospital sends for this stage. The member schedule is the insurer's own
    record, so it is not uploaded."""
    paths = []
    for name, document in truth["documents"].items():
        if document["stage"] != stage or document["role"] != "hospital_submission":
            continue
        if degraded:
            stem = name.replace("/", "__").removesuffix(".pdf")
            pages = sorted((root / "degraded").glob(f"{stem}__p*.jpg"))
            if len(pages) != document["page_count"]:
                raise SystemExit(f"{root.name}: degraded pages for {name} are not all present")
            paths += pages
        else:
            paths.append(root / name)
    return paths


def main() -> None:
    argv = sys.argv[1:]
    minimum = int(argv.pop(argv.index("--min-agree") + 1)) if "--min-agree" in argv else 0
    args = [a for a in argv if not a.startswith("--")]
    degraded, verbose, offline = (f in argv for f in ("--degraded", "--verbose", "--offline"))
    settings = get_settings()
    if offline:
        settings.synthetic_vision_enabled = True
        settings.vision_saved_answers_only = True
        settings.gemini_model = SAVED_ANSWERS_MODEL
        settings.vision_cache_dir = REPO_ROOT / "evals" / "fixtures" / "model_answers"
    elif not settings.synthetic_vision_enabled or not settings.gemini_api_key:
        raise SystemExit("Set SYNTHETIC_VISION_ENABLED=true and configure the Gemini key.")
    else:
        settings.vision_cache_dir = Path("var/vision_cache").resolve()
    agreed = total = 0
    unsafe = []
    with TemporaryDirectory() as directory:
        settings.environment = "test"
        settings.auth_mode = "dev"
        settings.database_url = f"sqlite:///{directory}/eval.db"
        settings.storage_dir = Path(directory) / "storage"
        command.upgrade(alembic_config(settings.database_url), "head")
        factory = get_session_factory()
        with factory() as db:
            seed_users(db)
            admin = db.scalar(select(User).where(User.role == Role.ADMIN))
            seed_policies(db, settings.reference_dir, verified_by=admin)
            seed_members(db, settings.reference_dir)
            db.commit()
        with TestClient(app) as client:
            for case_id in args or ["PA-001"]:
                root = case_dir(case_id)
                truth = json.loads((root / "truth.json").read_text(encoding="utf-8"))
                case = None
                for stage in ("PRE_AUTH", "DISCHARGE"):
                    files = [
                        ("files", (p.name, p.read_bytes()))
                        for p in uploads(root, truth, stage, degraded)
                    ]
                    started = monotonic()
                    url = f"/cases/{case['id']}/submissions" if case else "/cases"
                    sent = client.post(url, data={"stage": stage}, files=files, headers=DESK)
                    sent.raise_for_status()
                    case = case or sent.json()
                    assert run_once(factory, get_storage(), "eval")
                    detail = client.get(f"/cases/{case['id']}", headers=OFFICER).json()
                    submission = detail["submissions"][-1]
                    summary = submission["summary"]
                    outcome = summary["checks"]
                    expected = truth["adjudication"][stage]
                    issues = sorted(
                        {i for page in summary["reading"]["page_results"] for i in page["issues"]}
                    )
                    payable = outcome["payable_amount_inr"]
                    same_amount = (payable is None) == (expected["payable_amount"] is None) and (
                        payable is None or float(payable) == float(expected["payable_amount"])
                    )
                    same = outcome["lane"] == expected["expected_lane"] and same_amount
                    total += 1
                    agreed += same
                    easier = LANES.index(outcome["lane"]) < LANES.index(expected["expected_lane"])
                    if (payable is not None and not same_amount) or easier:
                        unsafe.append(f"{case_id} {stage}")
                    print(
                        json.dumps(
                            {
                                "case": case_id,
                                "stage": stage,
                                "agrees_with_answer_key": same,
                                "lane": outcome["lane"],
                                "expected_lane": expected["expected_lane"],
                                "payable_inr": payable,
                                "expected_payable_inr": expected["payable_amount"],
                                "pricing": outcome["pricing_status"],
                                "expected_pricing": expected["pricing_status"],
                                "unconfirmed_facts": outcome["unconfirmed_facts"],
                                "reasons": outcome["routing_reasons"],
                                "reading_issues": issues,
                                "pages": summary["pages"],
                                "seconds": round(monotonic() - started, 1),
                            }
                        ),
                        flush=True,
                    )
                    if verbose:
                        for document in submission["documents"]:
                            for item in document["fields"]:
                                if item["status"] != "AUTO":
                                    print(
                                        f"   review: {document['doc_type']}.{item['name']} "
                                        f"= {item['value']!r} ({item['status']})"
                                    )
                    if set(issues) & set(STOP):
                        raise SystemExit("The model refused further calls; stopping.")
    print(f"{agreed}/{total} stages agree with the answer key (lane and amount)")
    if unsafe:
        raise SystemExit(f"UNSAFE: wrong amount or easier lane than the answer key: {unsafe}")
    if agreed < minimum:
        raise SystemExit(f"Only {agreed} stages agree; at least {minimum} expected.")


if __name__ == "__main__":
    main()
