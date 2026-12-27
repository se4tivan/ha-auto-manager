"""Vehicle and per-vehicle statistics endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.schemas.common import Message, Page
from app.api.schemas.vehicles import VehicleCreate, VehicleDetail, VehicleRead, VehicleUpdate
from app.core.security import require_api_key
from app.reports.statistics import vehicle_statistics
from app.storage.database import get_db
from app.vehicles.service import (
    create_vehicle,
    deactivate_vehicle,
    get_vehicle,
    list_vehicles,
    update_vehicle,
    vehicle_last_event_date,
)

router = APIRouter(prefix="/vehicles", tags=["vehicles"], dependencies=[Depends(require_api_key)])


@router.get("", response_model=Page[VehicleRead])
def get_vehicles(
    include_inactive: bool = False,
    limit: int = Query(default=100, ge=1, le=500),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[VehicleRead]:
    rows, total = list_vehicles(
        session, include_inactive=include_inactive, limit=limit, offset=offset
    )
    return Page[VehicleRead](
        items=[VehicleRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("", response_model=VehicleRead, status_code=status.HTTP_201_CREATED)
def post_vehicle(payload: VehicleCreate, session: Session = Depends(get_db)) -> VehicleRead:
    vehicle = create_vehicle(session, payload)
    session.commit()
    return VehicleRead.model_validate(vehicle)


@router.get("/{vehicle_id}", response_model=VehicleDetail)
def get_vehicle_detail(
    vehicle_id: int,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session = Depends(get_db),
) -> VehicleDetail:
    vehicle = get_vehicle(session, vehicle_id)
    stats = vehicle_statistics(
        session, vehicle_id, period=period, from_date=from_date, to_date=to_date
    )
    data = VehicleRead.model_validate(vehicle).model_dump()
    data["stats"] = {
        "mileage": stats["mileage"],
        "fuel": stats["fuel"],
        "expenses": stats["expenses"],
        "maintenance": stats["maintenance"],
    }
    data["last_event_date"] = vehicle_last_event_date(session, vehicle_id)
    return VehicleDetail(**data)


@router.patch("/{vehicle_id}", response_model=VehicleRead)
def patch_vehicle(
    vehicle_id: int, payload: VehicleUpdate, session: Session = Depends(get_db)
) -> VehicleRead:
    vehicle = update_vehicle(session, vehicle_id, payload)
    session.commit()
    return VehicleRead.model_validate(vehicle)


@router.delete("/{vehicle_id}", response_model=Message)
def delete_vehicle(vehicle_id: int, session: Session = Depends(get_db)) -> Message:
    deactivate_vehicle(session, vehicle_id)
    session.commit()
    return Message(
        message="Автомобиль деактивирован. История сохранена.",
        details={"vehicle_id": vehicle_id},
    )


@router.get("/{vehicle_id}/statistics")
def get_vehicle_statistics(
    vehicle_id: int,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session = Depends(get_db),
) -> dict:
    return vehicle_statistics(
        session, vehicle_id, period=period, from_date=from_date, to_date=to_date
    )
