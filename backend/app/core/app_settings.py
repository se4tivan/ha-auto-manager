"""Application settings storage with typed helpers."""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import DEFAULT_SETTINGS
from app.storage.models import ApplicationSettings

ALLOWED_KEYS = frozenset(DEFAULT_SETTINGS)


def get_all(session: Session) -> dict[str, str]:
    values = dict(DEFAULT_SETTINGS)
    for row in session.scalars(select(ApplicationSettings)).all():
        if row.key in ALLOWED_KEYS:
            values[row.key] = row.value
    return values


def get_value(session: Session, key: str, default: str | None = None) -> str:
    values = get_all(session)
    return values.get(key, default if default is not None else "")


def set_values(session: Session, values: dict[str, str]) -> dict[str, str]:
    for key, value in values.items():
        if key not in ALLOWED_KEYS:
            continue
        row = session.get(ApplicationSettings, key)
        if row is None:
            session.add(ApplicationSettings(key=key, value=str(value)))
        else:
            row.value = str(value)
    session.flush()
    return get_all(session)


def base_currency(session: Session) -> str:
    return get_value(session, "currency", "EUR")


def language(session: Session) -> str:
    return get_value(session, "language", "ru")
