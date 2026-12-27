"""API-key authentication and signed download links.

If ``AUTO_MANAGER_API_KEY`` is empty authentication is disabled (safe default
for a loopback-only installation).  Production deployments must set a key.

File downloads use a short HMAC token derived from the API key so that links
shown in Home Assistant remain clickable in a browser without exposing the key.
The regular ``X-API-Key`` header keeps working for the built-in UI.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets
from urllib.parse import quote

from fastapi import Header, HTTPException, status

from app.config import settings


def _extract_key(header_key: str | None, authorization: str | None) -> str | None:
    if header_key:
        return header_key
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    return None


async def require_api_key(
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> None:
    """FastAPI dependency enforcing the configured API key."""

    expected = settings.api_key
    if not expected:
        return
    supplied = _extract_key(x_api_key, authorization)
    if not supplied or not secrets.compare_digest(supplied, expected):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный или отсутствующий API-ключ",
            headers={"WWW-Authenticate": "Bearer"},
        )


def download_token(filename: str) -> str | None:
    """Return a deterministic HMAC token for a download file name."""

    if not settings.api_key:
        return None
    digest = hmac.new(
        settings.api_key.encode("utf-8"),
        filename.encode("utf-8"),
        hashlib.sha256,
    )
    return digest.hexdigest()[:32]


def signed_url_for(path: str, signing_value: str) -> str:
    """Append a download token for an arbitrary path and signing value."""

    token = download_token(signing_value)
    if token is None:
        return path
    separator = "&" if "?" in path else "?"
    return f"{path}{separator}token={token}"


def signed_download_url(base_path: str, filename: str) -> str:
    """Append a download token when authentication is enabled."""

    path = f"{base_path}/{quote(filename)}"
    return signed_url_for(path, filename)


def require_download_access(
    filename: str,
    *,
    token: str | None = None,
    header_key: str | None = None,
    authorization: str | None = None,
) -> None:
    """Allow a download with either the API key header or a signed token."""

    expected = settings.api_key
    if not expected:
        return
    supplied_key = _extract_key(header_key, authorization)
    if supplied_key and secrets.compare_digest(supplied_key, expected):
        return
    expected_token = download_token(filename)
    if token and expected_token and secrets.compare_digest(token, expected_token):
        return
    raise HTTPException(
        status_code=status.HTTP_403_FORBIDDEN,
        detail="Ссылка на скачивание недействительна. Откройте её из Auto Manager.",
    )
