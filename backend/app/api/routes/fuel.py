"""Fuel endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.schemas.common import Message, Page
from app.api.schemas.fuel import FuelCreate, FuelRead, FuelUpdate
from app.core.security import require_api_key
from app.fuel.manager import (
    add_fuel,
    delete_fuel,
    list_fuel,
    statistics,
    update_fuel,
)
from app.storage.database import get_db

router = APIRouter(
    prefix="/vehicles/{vehicle_id}/fuel",
    tags=["fuel"],
    dependencies=[Depends(require_api_key)],
)


@router.get("", response_model=Page[FuelRead])
def get_fuel(
    vehicle_id: int,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = Query(default=200, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[FuelRead]:
    rows, total = list_fuel(
        session,
        vehicle_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
    return Page[FuelRead](
        items=[FuelRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=FuelRead, status_code=status.HTTP_201_CREATED)
def post_fuel(vehicle_id: int, payload: FuelCreate, session: Session = Depends(get_db)) -> FuelRead:
    record = add_fuel(session, vehicle_id, payload)
    session.commit()
    return FuelRead.model_validate(record)


@router.get("/statistics")
def get_fuel_statistics(
    vehicle_id: int,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session = Depends(get_db),
) -> dict:
    return statistics(session, vehicle_id, period=period, from_date=from_date, to_date=to_date)


@router.patch("/{record_id}", response_model=FuelRead)
def patch_fuel(
    vehicle_id: int,
    record_id: int,
    payload: FuelUpdate,
    session: Session = Depends(get_db),
) -> FuelRead:
    record = update_fuel(session, vehicle_id, record_id, payload)
    session.commit()
    return FuelRead.model_validate(record)


@router.delete("/{record_id}", response_model=Message)
def remove_fuel(vehicle_id: int, record_id: int, session: Session = Depends(get_db)) -> Message:
    delete_fuel(session, vehicle_id, record_id)
    session.commit()
    return Message(message="Заправка удалена, действие записано в аудит")
