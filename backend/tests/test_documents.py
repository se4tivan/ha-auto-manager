"""Document upload security tests."""

from __future__ import annotations

from pathlib import Path

import pytest
from app.config import settings
from app.core.exceptions import ValidationError
from app.documents.security import (
    ensure_within,
    extension_of,
    safe_original_name,
    validate_upload,
)


def test_safe_original_name_strips_paths_and_control_characters() -> None:
    assert safe_original_name("../../etc/passwd") == "passwd"
    assert safe_original_name("..\\..\\invoice.pdf") == "invoice.pdf"
    assert safe_original_name("bad\nname.pdf") == "bad name.pdf"


@pytest.mark.parametrize("name", ["..", ".", "   "])
def test_safe_original_name_rejects_empty(name: str) -> None:
    with pytest.raises(ValidationError):
        safe_original_name(name)


def test_validate_upload_extension_mime_and_size() -> None:
    assert validate_upload("photo.JPG", "image/jpeg", 10) == "photo.JPG"
    assert extension_of("photo.JPG") == ".jpg"

    with pytest.raises(ValidationError):
        validate_upload("script.exe", "application/octet-stream", 10)

    with pytest.raises(ValidationError):
        validate_upload("photo.jpg", "application/x-msdownload", 10)

    with pytest.raises(ValidationError):
        validate_upload("big.jpg", "image/jpeg", settings.max_upload_bytes + 1)


def test_ensure_within_blocks_traversal(tmp_path: Path) -> None:
    base = tmp_path / "documents"
    base.mkdir()
    inside = base / "1" / "file.pdf"
    inside.parent.mkdir()

    assert ensure_within(base, inside) == inside.resolve()
    with pytest.raises(ValidationError):
        ensure_within(base, tmp_path / "outside.pdf")
