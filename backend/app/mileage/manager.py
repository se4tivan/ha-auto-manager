"""Mileage manager."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas.mileage import MileageCreate, MileageUpdate
from app.core.audit import audit_changes, snapshot
from app.core.exceptions import NotFoundError, ValidationError
from app.mileage.calculator import (
    average_daily,
    distance_in_period,
    monthly_distances,
)
from app.storage.models import MileageRecord, Vehicle
from app.utils.date_utils import Period, resolve_period
from app.vehicles.service import get_vehicle, recalculate_current_odometer

SOURCE_LABELS = {
    "manual": "Ручной ввод",
    "fuel": "Заправка",
    "maintenance": "Обслуживание",
    "repair": "Ремонт",
    "oil": "Замена масла",
    "expense": "Расход",
    "import": "Импорт",
}


def last_odometer(session: Session, vehicle: Vehicle) -> Decimal:
    value = session.scalar(
        select(func.max(MileageRecord.odometer)).where(MileageRecord.vehicle_id == vehicle.id)
    )
    candidates = [vehicle.initial_odometer, vehicle.current_odometer]
    if value is not None:
        candidates.append(Decimal(value))
    return max(candidates)


def add_record(
    session: Session,
    vehicle_id: int,
    payload: MileageCreate,
    *,
    source: str | None = None,
    actor: str = "api",
    add_mileage_record: bool = True,
) -> tuple[MileageRecord | None, list[str]]:
    vehicle = get_vehicle(session, vehicle_id)
    previous = last_odometer(session, vehicle)
    warnings: list[str] = []
    if payload.odometer < previous and not payload.allow_decrease:
        raise ValidationError(
            "Новый пробег меньше последнего подтверждённого значения",
            details={
                "previous_odometer": float(previous),
                "new_odometer": float(payload.odometer),
                "hint": "Передайте allow_decrease=true, если это осознанная корректировка",
            },
        )
    if payload.odometer < previous:
        warnings.append(
            f"Пробег уменьшен с {previous} до {payload.odometer}; изменение записано в аудит"
        )
    if payload.odometer - previous > Decimal("50000"):
        warnings.append("Пробег вырос более чем на 50 000 км за одну запись — проверьте показание")

    record: MileageRecord | None = None
    if add_mileage_record:
        record = MileageRecord(
            vehicle_id=vehicle.id,
            event_date=payload.event_date,
            odometer=payload.odometer,
            source=source or payload.source,
            note=payload.note,
        )
        session.add(record)
        session.flush()
        audit_changes(session, record, entity="mileage", action="create", before=None, actor=actor)
    if payload.odometer >= vehicle.current_odometer:
        vehicle.current_odometer = payload.odometer
    session.flush()
    return record, warnings


def add_for_event(
    session: Session,
    vehicle_id: int,
    *,
    event_date: date,
    odometer: Decimal,
    source: str,
    note: str | None = None,
) -> MileageRecord:
    """Record an odometer reading that came from another event.

    Duplicate (same vehicle, date, odometer, source) readings are skipped.
    """

    vehicle = get_vehicle(session, vehicle_id)
    existing = session.scalar(
        select(MileageRecord).where(
            MileageRecord.vehicle_id == vehicle_id,
            MileageRecord.event_date == event_date,
            MileageRecord.odometer == odometer,
            MileageRecord.source == source,
        )
    )
    if existing is not None:
        return existing
    record = MileageRecord(
        vehicle_id=vehicle_id,
        event_date=event_date,
        odometer=odometer,
        source=source,
        note=note,
    )
    session.add(record)
    session.flush()
    if odometer > vehicle.current_odometer:
        vehicle.current_odometer = odometer
    return record


def update_record(
    session: Session,
    vehicle_id: int,
    record_id: int,
    payload: MileageUpdate,
    actor: str = "api",
) -> MileageRecord:
    vehicle = get_vehicle(session, vehicle_id)
    record = session.get(MileageRecord, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Запись пробега {record_id} не найдена")
    before = snapshot(record)
    data = payload.model_dump(exclude_unset=True, exclude={"allow_decrease"})
    new_odometer = Decimal(data.get("odometer", record.odometer))
    other_max = session.scalar(
        select(func.max(MileageRecord.odometer)).where(
            MileageRecord.vehicle_id == vehicle_id, MileageRecord.id != record_id
        )
    )
    minimum = max(vehicle.initial_odometer, Decimal(other_max or 0))
    if new_odometer < minimum and not payload.allow_decrease:
        raise ValidationError(
            "Скорректированный пробег меньше других подтверждённых показаний",
            details={"minimum_allowed": float(minimum)},
        )
    for key, value in data.items():
        setattr(record, key, value)
    session.flush()
    recalculate_current_odometer(session, vehicle)
    audit_changes(session, record, entity="mileage", action="update", before=before, actor=actor)
    return record


def delete_record(session: Session, vehicle_id: int, record_id: int, actor: str = "api") -> None:
    vehicle = get_vehicle(session, vehicle_id)
    record = session.get(MileageRecord, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Запись пробега {record_id} не найдена")
    before = snapshot(record)
    session.delete(record)
    session.flush()
    from app.core.audit import record_audit

    record_audit(
        session, entity="mileage", entity_id=record_id, action="delete", before=before, actor=actor
    )
    recalculate_current_odometer(session, vehicle)


def list_records(
    session: Session,
    vehicle_id: int,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 500,
    offset: int = 0,
) -> tuple[list[MileageRecord], int]:
    get_vehicle(session, vehicle_id)
    stmt = select(MileageRecord).where(MileageRecord.vehicle_id == vehicle_id)
    if from_date:
        stmt = stmt.where(MileageRecord.event_date >= from_date)
    if to_date:
        stmt = stmt.where(MileageRecord.event_date <= to_date)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(MileageRecord.event_date.desc(), MileageRecord.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(rows), total


def statistics(
    session: Session,
    vehicle_id: int,
    *,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    vehicle = get_vehicle(session, vehicle_id)
    resolved: Period = resolve_period(period, from_date, to_date)
    rows = session.execute(
        select(MileageRecord.event_date, MileageRecord.odometer)
        .where(MileageRecord.vehicle_id == vehicle_id)
        .order_by(MileageRecord.event_date, MileageRecord.id)
    ).all()
    points = [(row[0], Decimal(row[1])) for row in rows]
    distance = distance_in_period(points, resolved, vehicle.initial_odometer)
    days = 0
    if resolved.start and resolved.end:
        days = max(1, (resolved.end - resolved.start).days + 1)
    elif points:
        days = max(1, (points[-1][0] - points[0][0]).days + 1)
    daily = average_daily(distance, days)
    last_reading_date = points[-1][0] if points else None
    if vehicle.initial_odometer and vehicle.initial_odometer > 0:
        baseline = vehicle.initial_odometer
    else:
        baseline = min((value for _, value in points), default=vehicle.current_odometer)
    total_distance = max(Decimal("0"), vehicle.current_odometer - baseline)
    return {
        "current_odometer": float(vehicle.current_odometer),
        "initial_odometer": float(vehicle.initial_odometer),
        "total_distance": float(total_distance),
        "period": period,
        "period_distance": float(distance),
        "period_days": days,
        "average_daily": float(daily) if daily is not None else None,
        "last_reading_date": last_reading_date.isoformat() if last_reading_date else None,
        "readings_count": len(points),
        "monthly": {
            key: float(value)
            for key, value in monthly_distances(points, vehicle.initial_odometer).items()
        },
        "series": [
            {"date": event_date.isoformat(), "odometer": float(value)}
            for event_date, value in points
        ],
    }
