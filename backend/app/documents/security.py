"""File upload security helpers."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

from app.config import settings
from app.core.exceptions import ValidationError

ALLOWED_EXTENSIONS = frozenset(
    {
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".gif",
        ".heic",
        ".pdf",
        ".txt",
        ".doc",
        ".docx",
        ".xls",
        ".xlsx",
    }
)
ALLOWED_MIME_PREFIXES = ("image/", "application/pdf", "text/plain")
ALLOWED_MIME_EXACT = frozenset(
    {
        "application/msword",
        "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        "application/vnd.ms-excel",
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    }
)


def safe_original_name(filename: str) -> str:
    # Normalize Windows separators before taking the final path component so
    # both / and \ style traversal attempts are stripped.
    normalized = unicodedata.normalize("NFKC", filename or "file").replace("\\", "/")
    name = Path(normalized).name.replace("\x00", "")
    name = re.sub(r"[\r\n\t]+", " ", name).strip(" .")
    if not name or name in {".", ".."}:
        raise ValidationError("Некорректное имя файла")
    return name[:200]


def extension_of(filename: str) -> str:
    return Path(filename).suffix.lower()


def validate_upload(filename: str, content_type: str | None, size: int) -> str:
    original = safe_original_name(filename)
    extension = extension_of(original)
    if extension not in ALLOWED_EXTENSIONS:
        raise ValidationError(
            "Недопустимый тип файла",
            details={"allowed": sorted(ALLOWED_EXTENSIONS)},
        )
    if size > settings.max_upload_bytes:
        raise ValidationError(
            f"Файл больше {settings.max_upload_mb} МБ",
            details={"max_bytes": settings.max_upload_bytes},
        )
    if content_type and not (
        content_type.startswith(ALLOWED_MIME_PREFIXES) or content_type in ALLOWED_MIME_EXACT
    ):
        raise ValidationError("Недопустимый MIME-тип файла", details={"content_type": content_type})
    return original


def ensure_within(base: Path, candidate: Path) -> Path:
    base_resolved = base.resolve()
    path = candidate.resolve()
    try:
        path.relative_to(base_resolved)
    except ValueError as exc:
        raise ValidationError("Попытка доступа за пределы каталога документов") from exc
    return path
