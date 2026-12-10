"""Which document types belong to each upload stage, regardless of how they were read."""

import re
from pathlib import PurePath

from fastapi import HTTPException

from .models import Stage
from .uploads import CheckedUpload

DOCUMENT_STAGE = {
    "pre_auth_form": Stage.PRE_AUTH,
    "admission_note": Stage.PRE_AUTH,
    "investigation": Stage.PRE_AUTH,
    "id_card": Stage.PRE_AUTH,
    "discharge_summary": Stage.DISCHARGE,
    "final_bill": Stage.DISCHARGE,
}

PACKETS = {
    Stage.PRE_AUTH: "the request form, admission note, investigation report(s) and ID card",
    Stage.DISCHARGE: "the discharge summary and final itemised bill",
}


def wrong_stage(doc_type: str | None, stage: Stage) -> bool:
    return doc_type in DOCUMENT_STAGE and DOCUMENT_STAGE[doc_type] != stage


def check_filenames(uploads: list[CheckedUpload], stage: Stage) -> None:
    """Catch swapped sample packets before storing files. Classify other names after upload."""
    sample_names = {
        "cashless_request": "pre_auth_form",
        "kyc_card": "id_card",
        **{name: name for name in DOCUMENT_STAGE},
    }
    wrong = []
    for upload in uploads:
        stem = re.sub(r"[\s-]+", "_", PurePath(upload.filename).stem.casefold())
        doc_type = (
            "investigation" if re.fullmatch(r"investigation_\d+", stem) else sample_names.get(stem)
        )
        if wrong_stage(doc_type, stage):
            wrong.append(upload.filename)
    if wrong:
        name = "Pre-authorisation" if stage == Stage.PRE_AUTH else "Discharge"
        raise HTTPException(
            422, f"Wrong documents for {name}: {', '.join(wrong)}. Upload {PACKETS[stage]}."
        )
