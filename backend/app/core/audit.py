"""Audit trail helpers.

Every create/update/delete of historical data goes through here.  The audit log
is append-only from the application's point of view.
"""

from __future__ import annotations

import json
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import inspect
from sqlalchemy.orm import Session

from app.storage.models import AuditLog


def _json_default(value: Any) -> Any:
    if isinstance(value, Decimal):
        return str(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat()
    return str(value)


def snapshot(instance: Any) -> dict[str, Any]:
    if instance is None:
        return {}
    mapper = inspect(instance).mapper
    return {column.key: getattr(instance, column.key) for column in mapper.column_attrs}


def record_audit(
    session: Session,
    *,
    entity: str,
    entity_id: int,
    action: str,
    before: dict[str, Any] | None = None,
    after: dict[str, Any] | None = None,
    actor: str = "api",
) -> None:
    session.add(
        AuditLog(
            entity=entity,
            entity_id=entity_id,
            action=action,
            actor=actor,
            before_json=json.dumps(before or {}, ensure_ascii=False, default=_json_default),
            after_json=json.dumps(after or {}, ensure_ascii=False, default=_json_default),
        )
    )


def audit_changes(
    session: Session,
    instance: Any,
    *,
    entity: str,
    action: str,
    before: dict[str, Any] | None,
    actor: str = "api",
) -> None:
    record_audit(
        session,
        entity=entity,
        entity_id=int(instance.id),
        action=action,
        before=before,
        after=snapshot(instance),
        actor=actor,
    )
