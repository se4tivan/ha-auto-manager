"""Settings, backup, documents, health and metadata endpoints."""

from __future__ import annotations

from datetime import UTC, datetime

from fastapi import APIRouter, Depends, File, Form, Header, Query, UploadFile, status
from fastapi.responses import FileResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas.common import Message, Page
from app.api.schemas.expenses import SettingsRead, SettingsUpdate
from app.api.schemas.reports import AttachmentRead, BackupInfo, HealthResponse, RestoreRequest
from app.config import settings as app_config
from app.core.app_settings import get_all, set_values
from app.core.backup import (
    create_backup,
    list_backups,
    resolve_backup_path,
    restore_backup,
    verify_backup,
)
from app.core.constants import (
    EVENT_TO_CATEGORY,
    EVENT_TYPE_LABELS,
    EXPENSE_CATEGORY_LABELS,
    FUEL_TYPES,
    MAINTENANCE_PRESETS,
)
from app.core.security import (
    require_api_key,
    require_download_access,
    signed_url_for,
)
from app.documents.manager import (
    delete_attachment,
    get_attachment,
    list_attachments,
    path_for,
    save_upload,
)
from app.storage.database import get_db
from app.storage.models import Vehicle

router = APIRouter(dependencies=[Depends(require_api_key)], tags=["system"])
public_router = APIRouter(tags=["system"])

VERSION = "1.0.0"


@public_router.get("/health", response_model=HealthResponse)
def health(session: Session = Depends(get_db)) -> HealthResponse:
    vehicles = session.scalar(select(func.count()).select_from(Vehicle)) or 0
    return HealthResponse(
        status="ok",
        version=VERSION,
        database="ok",
        vehicles=vehicles,
        auth_enabled=bool(app_config.api_key),
        time=datetime.now(UTC),
    )


@router.get("/settings", response_model=SettingsRead)
def get_settings(session: Session = Depends(get_db)) -> SettingsRead:
    return SettingsRead.model_validate(get_all(session))


@router.patch("/settings", response_model=SettingsRead)
def patch_settings(payload: SettingsUpdate, session: Session = Depends(get_db)) -> SettingsRead:
    values = {
        key: str(value).upper() if key == "currency" else str(value)
        for key, value in payload.model_dump(exclude_unset=True).items()
        if value is not None
    }
    set_values(session, values)
    session.commit()
    return SettingsRead.model_validate(get_all(session))


@public_router.get("/meta/options")
def get_options() -> dict:
    return {
        "event_types": [
            {"code": code, "label": label} for code, label in EVENT_TYPE_LABELS.items()
        ],
        "expense_categories": [
            {"code": code, "label": label} for code, label in EXPENSE_CATEGORY_LABELS.items()
        ],
        "event_categories": dict(EVENT_TO_CATEGORY),
        "fuel_types": list(FUEL_TYPES),
        "maintenance_presets": [dict(item) for item in MAINTENANCE_PRESETS],
        "periods": [
            {"code": "month", "label": "Текущий месяц"},
            {"code": "prev_month", "label": "Предыдущий месяц"},
            {"code": "3m", "label": "Последние 3 месяца"},
            {"code": "6m", "label": "Последние 6 месяцев"},
            {"code": "year", "label": "Текущий год"},
            {"code": "prev_year", "label": "Предыдущий год"},
            {"code": "all", "label": "За всё время"},
            {"code": "custom", "label": "Произвольный период"},
        ],
        "version": VERSION,
    }


@router.post("/backup", response_model=BackupInfo, status_code=status.HTTP_201_CREATED)
def post_backup() -> BackupInfo:
    return BackupInfo.model_validate(create_backup())


@router.get("/backup", response_model=list[BackupInfo])
def get_backups() -> list[BackupInfo]:
    return [BackupInfo.model_validate(item) for item in list_backups()]


@public_router.get("/backup/download/{filename}")
def download_backup(
    filename: str,
    token: str | None = None,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> FileResponse:
    require_download_access(
        filename, token=token, header_key=x_api_key, authorization=authorization
    )
    path = resolve_backup_path(filename)
    return FileResponse(path, media_type="application/zip", filename=filename)


@router.post("/backup/verify/{filename}")
def post_verify_backup(filename: str) -> dict:
    path = resolve_backup_path(filename)
    manifest = verify_backup(path)
    return {
        "valid": True,
        "created_at": manifest.get("created_at"),
        "files": len(manifest.get("files", {})),
    }


@router.post("/backup/restore")
def post_restore(payload: RestoreRequest) -> dict:
    return restore_backup(payload.filename, confirm=payload.confirm)


# --------------------------------------------------------------------- documents


@router.post(
    "/documents/upload",
    response_model=AttachmentRead,
    status_code=status.HTTP_201_CREATED,
)
async def upload_document(
    file: UploadFile = File(...),
    vehicle_id: int | None = Form(default=None),
    event_type: str | None = Form(default=None),
    event_id: int | None = Form(default=None),
    session: Session = Depends(get_db),
) -> AttachmentRead:
    attachment = await save_upload(
        session,
        vehicle_id=vehicle_id,
        event_type=event_type,
        event_id=event_id,
        upload=file,
    )
    session.commit()
    data = AttachmentRead.model_validate(attachment)
    data.download_url = signed_url_for(
        f"/api/v1/documents/{attachment.id}/download", f"document:{attachment.id}"
    )
    return data


@router.get("/documents", response_model=Page[AttachmentRead])
def get_documents(
    vehicle_id: int | None = None,
    event_type: str | None = None,
    event_id: int | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[AttachmentRead]:
    rows, total = list_attachments(
        session,
        vehicle_id=vehicle_id,
        event_type=event_type,
        event_id=event_id,
        limit=limit,
        offset=offset,
    )
    items = []
    for row in rows:
        item = AttachmentRead.model_validate(row)
        item.download_url = signed_url_for(
            f"/api/v1/documents/{row.id}/download", f"document:{row.id}"
        )
        items.append(item)
    return Page[AttachmentRead](items=items, total=total, limit=limit, offset=offset)


@public_router.get("/documents/{attachment_id}/download")
def download_document(
    attachment_id: int,
    token: str | None = None,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
    session: Session = Depends(get_db),
) -> FileResponse:
    require_download_access(
        f"document:{attachment_id}",
        token=token,
        header_key=x_api_key,
        authorization=authorization,
    )
    attachment = get_attachment(session, attachment_id)
    path = path_for(attachment)
    return FileResponse(path, media_type=attachment.mime_type, filename=attachment.original_name)


@router.delete("/documents/{attachment_id}", response_model=Message)
def remove_document(attachment_id: int, session: Session = Depends(get_db)) -> Message:
    delete_attachment(session, attachment_id)
    session.commit()
    return Message(message="Документ удалён, действие записано в аудит")
