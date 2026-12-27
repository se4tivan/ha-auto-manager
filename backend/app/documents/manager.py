"""Attachment manager: safe storage, metadata and deletion."""

from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from fastapi import UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import settings
from app.core.audit import record_audit, snapshot
from app.core.exceptions import NotFoundError, ValidationError
from app.documents.security import (
    ensure_within,
    extension_of,
    safe_original_name,
    validate_upload,
)
from app.storage.models import Attachment
from app.vehicles.service import get_vehicle


async def save_upload(
    session: Session,
    *,
    vehicle_id: int | None,
    event_type: str | None,
    event_id: int | None,
    upload: UploadFile,
    actor: str = "api",
) -> Attachment:
    if vehicle_id is not None:
        get_vehicle(session, vehicle_id)
    original = safe_original_name(upload.filename or "file")
    extension = extension_of(original)
    content_type = upload.content_type
    validate_upload(original, content_type, 0)
    stored_name = f"{uuid.uuid4().hex}{extension}"
    target_dir = settings.documents_dir / (str(vehicle_id) if vehicle_id else "unassigned")
    target_dir.mkdir(parents=True, exist_ok=True)
    target = ensure_within(settings.documents_dir, target_dir / stored_name)

    digest = hashlib.sha256()
    size = 0
    try:
        with target.open("wb") as handle:
            while True:
                chunk = await upload.read(1024 * 1024)
                if not chunk:
                    break
                size += len(chunk)
                if size > settings.max_upload_bytes:
                    raise ValidationError(
                        f"Файл больше {settings.max_upload_mb} МБ",
                        details={"max_bytes": settings.max_upload_bytes},
                    )
                digest.update(chunk)
                handle.write(chunk)
    except Exception:
        target.unlink(missing_ok=True)
        raise
    finally:
        await upload.close()

    validate_upload(original, content_type, size)
    relative = target.relative_to(settings.documents_dir.resolve()).as_posix()
    attachment = Attachment(
        vehicle_id=vehicle_id,
        event_type=event_type,
        event_id=event_id,
        original_name=original,
        stored_name=stored_name,
        relative_path=relative,
        mime_type=content_type or "application/octet-stream",
        size_bytes=size,
        sha256=digest.hexdigest(),
    )
    session.add(attachment)
    session.flush()
    record_audit(
        session,
        entity="attachment",
        entity_id=attachment.id,
        action="create",
        after=snapshot(attachment),
        actor=actor,
    )
    return attachment


def get_attachment(session: Session, attachment_id: int) -> Attachment:
    attachment = session.get(Attachment, attachment_id)
    if attachment is None:
        raise NotFoundError(f"Документ {attachment_id} не найден")
    return attachment


def path_for(attachment: Attachment) -> Path:
    candidate = settings.documents_dir / attachment.relative_path
    path = ensure_within(settings.documents_dir, candidate)
    if not path.is_file():
        raise NotFoundError("Файл документа отсутствует на диске")
    return path


def list_attachments(
    session: Session,
    *,
    vehicle_id: int | None = None,
    event_type: str | None = None,
    event_id: int | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[Attachment], int]:
    from sqlalchemy import func

    stmt = select(Attachment)
    if vehicle_id is not None:
        stmt = stmt.where(Attachment.vehicle_id == vehicle_id)
    if event_type:
        stmt = stmt.where(Attachment.event_type == event_type)
    if event_id is not None:
        stmt = stmt.where(Attachment.event_id == event_id)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(stmt.order_by(Attachment.id.desc()).limit(limit).offset(offset)).all()
    return list(rows), total


def delete_attachment(session: Session, attachment_id: int, actor: str = "api") -> None:
    attachment = get_attachment(session, attachment_id)
    before = snapshot(attachment)
    try:
        path = path_for(attachment)
    except NotFoundError:
        path = None
    if path is not None:
        path.unlink(missing_ok=True)
    session.delete(attachment)
    session.flush()
    record_audit(
        session,
        entity="attachment",
        entity_id=attachment_id,
        action="delete",
        before=before,
        actor=actor,
    )
