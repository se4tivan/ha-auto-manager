"""Vehicle service: CRUD, soft deletion and odometer reconciliation."""

from __future__ import annotations

from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas.vehicles import VehicleCreate, VehicleUpdate
from app.core.audit import audit_changes, snapshot
from app.core.exceptions import ConflictError, NotFoundError
from app.storage.models import (
    ExpenseRecord,
    FuelRecord,
    MaintenanceRecord,
    MileageRecord,
    OilChange,
    RepairRecord,
    Vehicle,
)


def list_vehicles(
    session: Session, *, include_inactive: bool = False, limit: int = 100, offset: int = 0
) -> tuple[list[Vehicle], int]:
    stmt = select(Vehicle)
    if not include_inactive:
        stmt = stmt.where(Vehicle.is_active.is_(True))
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(stmt.order_by(Vehicle.id).limit(limit).offset(offset)).all()
    return list(rows), total


def get_vehicle(session: Session, vehicle_id: int) -> Vehicle:
    vehicle = session.get(Vehicle, vehicle_id)
    if vehicle is None:
        raise NotFoundError(f"Автомобиль {vehicle_id} не найден")
    return vehicle


def _default_name(payload: VehicleCreate) -> str:
    if payload.name:
        return payload.name.strip()
    year = f" ({payload.year})" if payload.year else ""
    return f"{payload.make} {payload.model}{year}".strip()


def create_vehicle(session: Session, payload: VehicleCreate, actor: str = "api") -> Vehicle:
    name = _default_name(payload)
    exists = session.scalar(select(Vehicle).where(func.lower(Vehicle.name) == name.lower()))
    if exists is not None:
        raise ConflictError(f"Автомобиль с названием «{name}» уже существует")
    data = payload.model_dump(exclude={"name"})
    vehicle = Vehicle(**data, name=name, current_odometer=payload.initial_odometer)
    session.add(vehicle)
    session.flush()
    audit_changes(session, vehicle, entity="vehicle", action="create", before=None, actor=actor)
    return vehicle


def update_vehicle(
    session: Session, vehicle_id: int, payload: VehicleUpdate, actor: str = "api"
) -> Vehicle:
    vehicle = get_vehicle(session, vehicle_id)
    before = snapshot(vehicle)
    data = payload.model_dump(exclude_unset=True)
    if not data:
        return vehicle
    for key, value in data.items():
        setattr(vehicle, key, value)
    if "initial_odometer" in data and data["initial_odometer"] is not None:
        recalculate_current_odometer(session, vehicle)
    session.flush()
    audit_changes(session, vehicle, entity="vehicle", action="update", before=before, actor=actor)
    return vehicle


def deactivate_vehicle(session: Session, vehicle_id: int, actor: str = "api") -> Vehicle:
    """Soft delete: history is never physically removed."""

    vehicle = get_vehicle(session, vehicle_id)
    before = snapshot(vehicle)
    vehicle.is_active = False
    session.flush()
    audit_changes(
        session, vehicle, entity="vehicle", action="deactivate", before=before, actor=actor
    )
    return vehicle


def recalculate_current_odometer(session: Session, vehicle: Vehicle) -> Decimal:
    values = [vehicle.initial_odometer or Decimal("0")]
    for model in (MileageRecord, FuelRecord, OilChange, MaintenanceRecord, RepairRecord):
        value = session.scalar(
            select(func.max(model.odometer)).where(model.vehicle_id == vehicle.id)
        )
        if value is not None:
            values.append(Decimal(value))
    value = session.scalar(
        select(func.max(ExpenseRecord.odometer)).where(ExpenseRecord.vehicle_id == vehicle.id)
    )
    if value is not None:
        values.append(Decimal(value))
    vehicle.current_odometer = max(values)
    return vehicle.current_odometer


def vehicle_last_event_date(session: Session, vehicle_id: int):
    from app.storage.models import MileageRecord as MR

    dates = []
    for model in (MR, FuelRecord, OilChange, MaintenanceRecord, RepairRecord, ExpenseRecord):
        value = session.scalar(
            select(func.max(model.event_date)).where(model.vehicle_id == vehicle_id)
        )
        if value is not None:
            dates.append(value)
    return max(dates) if dates else None
