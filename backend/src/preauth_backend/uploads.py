"""Checks on uploaded files. The type is decided from the file's first bytes, not from the
name or the content type the browser claims."""

import hashlib
import re
from dataclasses import dataclass
from pathlib import PurePath

from fastapi import HTTPException, UploadFile, status

from .config import Settings

SIGNATURES = {
    b"%PDF-": ("application/pdf", ".pdf"),
    b"\xff\xd8\xff": ("image/jpeg", ".jpg"),
    b"\x89PNG\r\n\x1a\n": ("image/png", ".png"),
}


@dataclass(frozen=True)
class CheckedUpload:
    filename: str
    content_type: str
    extension: str
    data: bytes
    sha256: str


def safe_filename(name: str | None) -> str:
    base = PurePath((name or "").replace("\\", "/")).name
    base = re.sub(r"[^\w.\- ()]", "_", base).strip(" .")
    return base[:150] or "document"


def sniff(data: bytes) -> tuple[str, str] | None:
    for signature, kind in SIGNATURES.items():
        if data.startswith(signature):
            return kind
    return None


def check_uploads(files: list[UploadFile], settings: Settings) -> list[CheckedUpload]:
    if not files:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "At least one file is required")
    if len(files) > settings.max_files_per_upload:
        raise HTTPException(
            status.HTTP_413_CONTENT_TOO_LARGE,
            f"Too many files: at most {settings.max_files_per_upload} per upload",
        )
    limit = settings.max_upload_mb * 1024 * 1024
    checked = []
    for upload in files:
        name = safe_filename(upload.filename)
        data = upload.file.read(limit + 1)
        if len(data) > limit:
            raise HTTPException(
                status.HTTP_413_CONTENT_TOO_LARGE,
                f"{name} is larger than {settings.max_upload_mb} MB",
            )
        kind = sniff(data)
        if kind is None:
            raise HTTPException(
                status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
                f"{name} is not a PDF, JPEG or PNG file",
            )
        checked.append(
            CheckedUpload(name, kind[0], kind[1], data, hashlib.sha256(data).hexdigest())
        )
    return checked
