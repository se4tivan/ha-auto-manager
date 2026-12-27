"""Mileage endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.schemas.common import Message, Page
from app.api.schemas.mileage import MileageAddResult, MileageCreate, MileageRead, MileageUpdate
from app.core.security import require_api_key
from app.mileage.manager import (
    add_record,
    delete_record,
    list_records,
    statistics,
    update_record,
)
from app.storage.database import get_db
from app.vehicles.service import get_vehicle

router = APIRouter(
    prefix="/vehicles/{vehicle_id}/mileage",
    tags=["mileage"],
    dependencies=[Depends(require_api_key)],
)


@router.get("", response_model=Page[MileageRead])
def get_mileage(
    vehicle_id: int,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = Query(default=500, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[MileageRead]:
    rows, total = list_records(
        session,
        vehicle_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
    return Page[MileageRead](
        items=[MileageRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=MileageAddResult, status_code=status.HTTP_201_CREATED)
def post_mileage(
    vehicle_id: int, payload: MileageCreate, session: Session = Depends(get_db)
) -> MileageAddResult:
    record, warnings = add_record(session, vehicle_id, payload)
    session.commit()
    vehicle = get_vehicle(session, vehicle_id)
    assert record is not None
    return MileageAddResult(
        record=MileageRead.model_validate(record),
        current_odometer=vehicle.current_odometer,
        warnings=warnings,
    )


@router.get("/statistics")
def get_mileage_statistics(
    vehicle_id: int,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session = Depends(get_db),
) -> dict:
    return statistics(session, vehicle_id, period=period, from_date=from_date, to_date=to_date)


@router.patch("/{record_id}", response_model=MileageRead)
def patch_mileage(
    vehicle_id: int,
    record_id: int,
    payload: MileageUpdate,
    session: Session = Depends(get_db),
) -> MileageRead:
    record = update_record(session, vehicle_id, record_id, payload)
    session.commit()
    return MileageRead.model_validate(record)


@router.delete("/{record_id}", response_model=Message)
def remove_mileage(vehicle_id: int, record_id: int, session: Session = Depends(get_db)) -> Message:
    delete_record(session, vehicle_id, record_id)
    session.commit()
    return Message(message="Запись пробега удалена, действие записано в аудит")
