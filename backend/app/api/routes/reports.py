"""Report endpoints: Excel, CSV and tokenized downloads."""

from __future__ import annotations

from datetime import date
from urllib.parse import quote

from fastapi import APIRouter, Depends, Header, Query
from fastapi.responses import FileResponse, Response
from sqlalchemy.orm import Session

from app.api.schemas.reports import ExportRequest, ExportResult
from app.core.security import require_api_key, require_download_access
from app.reports.csv_export import ENTITIES, export_csv
from app.reports.excel_export import export_excel, resolve_export_path
from app.storage.database import get_db

router = APIRouter(prefix="/reports", tags=["reports"], dependencies=[Depends(require_api_key)])
download_router = APIRouter(prefix="/reports", tags=["reports"])


@router.get("/excel", response_model=ExportResult)
def get_excel(
    vehicle_id: int | None = None,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session = Depends(get_db),
) -> ExportResult:
    payload = ExportRequest(
        vehicle_id=vehicle_id, period=period, from_date=from_date, to_date=to_date
    )
    return ExportResult.model_validate(export_excel(session, payload))


@router.post("/excel", response_model=ExportResult)
def post_excel(payload: ExportRequest, session: Session = Depends(get_db)) -> ExportResult:
    return ExportResult.model_validate(export_excel(session, payload))


@download_router.get("/download/{filename}")
def download_excel(
    filename: str,
    token: str | None = None,
    x_api_key: str | None = Header(default=None, alias="X-API-Key"),
    authorization: str | None = Header(default=None),
) -> FileResponse:
    require_download_access(
        filename, token=token, header_key=x_api_key, authorization=authorization
    )
    path = resolve_export_path(filename)
    return FileResponse(
        path,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        filename=filename,
    )


@router.get("/csv")
def download_csv(
    entity: str = Query(default="expenses", description=f"Одно из: {', '.join(ENTITIES)}"),
    vehicle_id: int | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session = Depends(get_db),
) -> Response:
    data, filename = export_csv(
        session,
        entity=entity,
        vehicle_id=vehicle_id,
        start=from_date,
        end=to_date,
    )
    return Response(
        content=data,
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f"attachment; filename*=UTF-8''{quote(filename)}",
        },
    )
