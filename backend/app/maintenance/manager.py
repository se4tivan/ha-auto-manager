"""Oil changes, maintenance, repairs and schedules."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import delete as sql_delete
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas.maintenance import (
    MaintenanceCreate,
    OilChangeCreate,
    RepairCreate,
    ScheduleCreate,
    ScheduleUpdate,
)
from app.core.audit import audit_changes, record_audit, snapshot
from app.core.constants import EXPENSE_CATEGORIES
from app.core.exceptions import NotFoundError, ValidationError
from app.expenses.ledger import delete_source_expense, upsert_source_expense
from app.maintenance.reminders import evaluate_schedule, oil_status, vehicle_statuses
from app.mileage.manager import add_for_event, last_odometer
from app.storage.models import (
    MaintenanceRecord,
    MaintenanceSchedule,
    OilChange,
    RepairRecord,
    ServiceItem,
)
from app.utils.date_utils import add_months
from app.utils.decimal_utils import money, odo
from app.vehicles.service import get_vehicle, recalculate_current_odometer

# --------------------------------------------------------------------------- oil


def _oil_total(payload: OilChangeCreate) -> Decimal:
    if payload.total_cost is not None:
        return money(payload.total_cost)
    return money(payload.oil_cost + payload.filter_cost + payload.labor_cost)


def _apply_oil_targets(record: OilChange, *, recompute: bool = False) -> None:
    if record.interval_km is not None and (recompute or record.next_odometer is None):
        record.next_odometer = odo(Decimal(record.odometer) + Decimal(record.interval_km))
    if record.interval_months is not None and (recompute or record.next_date is None):
        record.next_date = add_months(record.event_date, record.interval_months)


def add_oil_change(
    session: Session, vehicle_id: int, payload: OilChangeCreate, actor: str = "api"
) -> OilChange:
    vehicle = get_vehicle(session, vehicle_id)
    if payload.odometer < last_odometer(session, vehicle):
        raise ValidationError(
            "Пробег замены масла меньше последнего подтверждённого пробега",
            details={"previous_odometer": float(last_odometer(session, vehicle))},
        )
    record = OilChange(
        vehicle_id=vehicle.id,
        event_date=payload.event_date,
        odometer=payload.odometer,
        brand=payload.brand,
        oil_name=payload.oil_name,
        viscosity=payload.viscosity,
        volume_l=payload.volume_l,
        oil_cost=money(payload.oil_cost),
        filter_cost=money(payload.filter_cost),
        labor_cost=money(payload.labor_cost),
        total_cost=_oil_total(payload),
        currency=(payload.currency or vehicle.currency).upper(),
        service_provider_id=payload.service_provider_id,
        service_name=payload.service_name,
        note=payload.note,
        interval_km=payload.interval_km,
        interval_months=payload.interval_months,
        next_odometer=payload.next_odometer,
        next_date=payload.next_date,
    )
    _apply_oil_targets(record)
    session.add(record)
    session.flush()
    add_for_event(
        session,
        vehicle.id,
        event_date=record.event_date,
        odometer=record.odometer,
        source="oil",
        note="Одометр при замене масла",
    )
    upsert_source_expense(
        session,
        vehicle_id=vehicle.id,
        source_type="oil",
        source_id=record.id,
        event_date=record.event_date,
        category="oil",
        amount=record.total_cost,
        currency=record.currency,
        odometer=record.odometer,
        description="Замена масла",
    )
    recalculate_current_odometer(session, vehicle)
    audit_changes(session, record, entity="oil_change", action="create", before=None, actor=actor)
    return record


def update_oil_change(
    session: Session, vehicle_id: int, record_id: int, payload: dict, actor: str = "api"
) -> OilChange:
    vehicle = get_vehicle(session, vehicle_id)
    record = session.get(OilChange, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Замена масла {record_id} не найдена")
    before = snapshot(record)
    interval_changed = "interval_km" in payload or "interval_months" in payload
    for key, value in payload.items():
        if hasattr(record, key):
            setattr(record, key, value)
    if any(key in payload for key in {"oil_cost", "filter_cost", "labor_cost", "total_cost"}):
        record.total_cost = money(
            payload.get("total_cost", record.oil_cost + record.filter_cost + record.labor_cost)
        )
    _apply_oil_targets(record, recompute=interval_changed)
    session.flush()
    upsert_source_expense(
        session,
        vehicle_id=vehicle.id,
        source_type="oil",
        source_id=record.id,
        event_date=record.event_date,
        category="oil",
        amount=record.total_cost,
        currency=record.currency,
        odometer=record.odometer,
        description="Замена масла",
    )
    recalculate_current_odometer(session, vehicle)
    audit_changes(session, record, entity="oil_change", action="update", before=before, actor=actor)
    return record


def delete_oil_change(
    session: Session, vehicle_id: int, record_id: int, actor: str = "api"
) -> None:
    vehicle = get_vehicle(session, vehicle_id)
    record = session.get(OilChange, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Замена масла {record_id} не найдена")
    before = snapshot(record)
    delete_source_expense(session, "oil", record.id)
    session.delete(record)
    session.flush()
    record_audit(
        session,
        entity="oil_change",
        entity_id=record_id,
        action="delete",
        before=before,
        actor=actor,
    )
    recalculate_current_odometer(session, vehicle)


def list_oil_changes(
    session: Session,
    vehicle_id: int,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[OilChange], int]:
    get_vehicle(session, vehicle_id)
    stmt = select(OilChange).where(OilChange.vehicle_id == vehicle_id)
    if from_date:
        stmt = stmt.where(OilChange.event_date >= from_date)
    if to_date:
        stmt = stmt.where(OilChange.event_date <= to_date)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(OilChange.event_date.desc(), OilChange.id.desc()).limit(limit).offset(offset)
    ).all()
    return list(rows), total


def get_oil_status(session: Session, vehicle_id: int) -> dict:
    return oil_status(session, vehicle_id)


# --------------------------------------------------------------- service items


def _items_for(session: Session, parent_type: str, parent_id: int) -> list[ServiceItem]:
    return list(
        session.scalars(
            select(ServiceItem)
            .where(ServiceItem.parent_type == parent_type, ServiceItem.parent_id == parent_id)
            .order_by(ServiceItem.id)
        ).all()
    )


def _sync_items(
    session: Session,
    parent_type: str,
    parent_id: int,
    items: list,
) -> tuple[Decimal, list[ServiceItem]]:
    session.execute(
        sql_delete(ServiceItem).where(
            ServiceItem.parent_type == parent_type, ServiceItem.parent_id == parent_id
        )
    )
    created: list[ServiceItem] = []
    total = Decimal("0")
    for item in items:
        amount = (
            item.amount
            if getattr(item, "amount", None) is not None
            else (Decimal(item.quantity) * Decimal(item.unit_price))
        )
        row = ServiceItem(
            parent_type=parent_type,
            parent_id=parent_id,
            name=item.name,
            part_number=item.part_number,
            quantity=item.quantity,
            unit_price=money(item.unit_price),
            amount=money(amount),
        )
        session.add(row)
        created.append(row)
        total += money(amount)
    session.flush()
    return money(total), created


def _expense_category(category: str, fallback: str) -> str:
    return category if category in EXPENSE_CATEGORIES else fallback


# ------------------------------------------------------------------- maintenance


def add_maintenance(
    session: Session, vehicle_id: int, payload: MaintenanceCreate, actor: str = "api"
) -> MaintenanceRecord:
    vehicle = get_vehicle(session, vehicle_id)
    if payload.odometer < last_odometer(session, vehicle):
        raise ValidationError("Пробег меньше последнего подтверждённого")
    record = MaintenanceRecord(
        vehicle_id=vehicle.id,
        category=payload.category,
        title=payload.title,
        event_date=payload.event_date,
        odometer=payload.odometer,
        parts_cost=money(payload.parts_cost),
        labor_cost=money(payload.labor_cost),
        currency=(payload.currency or vehicle.currency).upper(),
        service_provider_id=payload.service_provider_id,
        service_name=payload.service_name,
        note=payload.note,
    )
    session.add(record)
    session.flush()
    items_total, created_items = _sync_items(session, "maintenance", record.id, payload.items)
    record.items = created_items
    if payload.items and payload.parts_cost == 0:
        record.parts_cost = items_total
    record.total_cost = (
        money(payload.total_cost)
        if payload.total_cost is not None
        else money(record.parts_cost + record.labor_cost)
    )
    add_for_event(
        session,
        vehicle.id,
        event_date=record.event_date,
        odometer=record.odometer,
        source="maintenance",
        note="Одометр при обслуживании",
    )
    upsert_source_expense(
        session,
        vehicle_id=vehicle.id,
        source_type="maintenance",
        source_id=record.id,
        event_date=record.event_date,
        category=_expense_category(record.category, "maintenance"),
        amount=record.total_cost,
        currency=record.currency,
        odometer=record.odometer,
        description=record.title,
    )
    recalculate_current_odometer(session, vehicle)
    audit_changes(session, record, entity="maintenance", action="create", before=None, actor=actor)
    return record


def get_maintenance(session: Session, vehicle_id: int, record_id: int) -> MaintenanceRecord:
    record = session.get(MaintenanceRecord, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Обслуживание {record_id} не найдено")
    record.items = _items_for(session, "maintenance", record.id)
    return record


def list_maintenance(
    session: Session,
    vehicle_id: int,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[MaintenanceRecord], int]:
    get_vehicle(session, vehicle_id)
    stmt = select(MaintenanceRecord).where(MaintenanceRecord.vehicle_id == vehicle_id)
    if from_date:
        stmt = stmt.where(MaintenanceRecord.event_date >= from_date)
    if to_date:
        stmt = stmt.where(MaintenanceRecord.event_date <= to_date)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(MaintenanceRecord.event_date.desc(), MaintenanceRecord.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    for row in rows:
        row.items = _items_for(session, "maintenance", row.id)
    return list(rows), total


def update_maintenance(
    session: Session, vehicle_id: int, record_id: int, payload: dict, actor: str = "api"
) -> MaintenanceRecord:
    vehicle = get_vehicle(session, vehicle_id)
    record = get_maintenance(session, vehicle_id, record_id)
    before = snapshot(record)
    items = payload.pop("items", None)
    for key, value in payload.items():
        if hasattr(record, key) and key not in {"total_cost"}:
            setattr(record, key, value)
    if items is not None:
        items_total, _ = _sync_items(session, "maintenance", record.id, items)
        if record.parts_cost == 0:
            record.parts_cost = items_total
    if "total_cost" in payload and payload["total_cost"] is not None:
        record.total_cost = money(payload["total_cost"])
    else:
        record.total_cost = money(record.parts_cost + record.labor_cost)
    session.flush()
    upsert_source_expense(
        session,
        vehicle_id=vehicle.id,
        source_type="maintenance",
        source_id=record.id,
        event_date=record.event_date,
        category=_expense_category(record.category, "maintenance"),
        amount=record.total_cost,
        currency=record.currency,
        odometer=record.odometer,
        description=record.title,
    )
    recalculate_current_odometer(session, vehicle)
    audit_changes(
        session, record, entity="maintenance", action="update", before=before, actor=actor
    )
    record.items = _items_for(session, "maintenance", record.id)
    return record


def delete_maintenance(
    session: Session, vehicle_id: int, record_id: int, actor: str = "api"
) -> None:
    vehicle = get_vehicle(session, vehicle_id)
    record = session.get(MaintenanceRecord, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Обслуживание {record_id} не найдено")
    before = snapshot(record)
    session.execute(
        sql_delete(ServiceItem).where(
            ServiceItem.parent_type == "maintenance", ServiceItem.parent_id == record.id
        )
    )
    delete_source_expense(session, "maintenance", record.id)
    session.delete(record)
    session.flush()
    record_audit(
        session,
        entity="maintenance",
        entity_id=record_id,
        action="delete",
        before=before,
        actor=actor,
    )
    recalculate_current_odometer(session, vehicle)


# ----------------------------------------------------------------------- repairs


def add_repair(
    session: Session, vehicle_id: int, payload: RepairCreate, actor: str = "api"
) -> RepairRecord:
    vehicle = get_vehicle(session, vehicle_id)
    if payload.odometer < last_odometer(session, vehicle):
        raise ValidationError("Пробег меньше последнего подтверждённого")
    record = RepairRecord(
        vehicle_id=vehicle.id,
        category=payload.category,
        title=payload.title,
        description=payload.description,
        event_date=payload.event_date,
        odometer=payload.odometer,
        parts_cost=money(payload.parts_cost),
        labor_cost=money(payload.labor_cost),
        currency=(payload.currency or vehicle.currency).upper(),
        service_provider_id=payload.service_provider_id,
        service_name=payload.service_name,
        note=payload.note,
    )
    session.add(record)
    session.flush()
    items_total, created_items = _sync_items(session, "repair", record.id, payload.items)
    record.items = created_items
    if payload.items and payload.parts_cost == 0:
        record.parts_cost = items_total
    record.total_cost = (
        money(payload.total_cost)
        if payload.total_cost is not None
        else money(record.parts_cost + record.labor_cost)
    )
    add_for_event(
        session,
        vehicle.id,
        event_date=record.event_date,
        odometer=record.odometer,
        source="repair",
        note="Одометр при ремонте",
    )
    upsert_source_expense(
        session,
        vehicle_id=vehicle.id,
        source_type="repair",
        source_id=record.id,
        event_date=record.event_date,
        category=_expense_category(record.category, "repair"),
        amount=record.total_cost,
        currency=record.currency,
        odometer=record.odometer,
        description=record.title,
    )
    recalculate_current_odometer(session, vehicle)
    audit_changes(session, record, entity="repair", action="create", before=None, actor=actor)
    return record


def get_repair(session: Session, vehicle_id: int, record_id: int) -> RepairRecord:
    record = session.get(RepairRecord, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Ремонт {record_id} не найден")
    record.items = _items_for(session, "repair", record.id)
    return record


def list_repairs(
    session: Session,
    vehicle_id: int,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 100,
    offset: int = 0,
) -> tuple[list[RepairRecord], int]:
    get_vehicle(session, vehicle_id)
    stmt = select(RepairRecord).where(RepairRecord.vehicle_id == vehicle_id)
    if from_date:
        stmt = stmt.where(RepairRecord.event_date >= from_date)
    if to_date:
        stmt = stmt.where(RepairRecord.event_date <= to_date)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(RepairRecord.event_date.desc(), RepairRecord.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    for row in rows:
        row.items = _items_for(session, "repair", row.id)
    return list(rows), total


def update_repair(
    session: Session, vehicle_id: int, record_id: int, payload: dict, actor: str = "api"
) -> RepairRecord:
    vehicle = get_vehicle(session, vehicle_id)
    record = get_repair(session, vehicle_id, record_id)
    before = snapshot(record)
    items = payload.pop("items", None)
    for key, value in payload.items():
        if hasattr(record, key) and key not in {"total_cost"}:
            setattr(record, key, value)
    if items is not None:
        items_total, _ = _sync_items(session, "repair", record.id, items)
        if record.parts_cost == 0:
            record.parts_cost = items_total
    if "total_cost" in payload and payload["total_cost"] is not None:
        record.total_cost = money(payload["total_cost"])
    else:
        record.total_cost = money(record.parts_cost + record.labor_cost)
    session.flush()
    upsert_source_expense(
        session,
        vehicle_id=vehicle.id,
        source_type="repair",
        source_id=record.id,
        event_date=record.event_date,
        category=_expense_category(record.category, "repair"),
        amount=record.total_cost,
        currency=record.currency,
        odometer=record.odometer,
        description=record.title,
    )
    recalculate_current_odometer(session, vehicle)
    audit_changes(session, record, entity="repair", action="update", before=before, actor=actor)
    record.items = _items_for(session, "repair", record.id)
    return record


def delete_repair(session: Session, vehicle_id: int, record_id: int, actor: str = "api") -> None:
    vehicle = get_vehicle(session, vehicle_id)
    record = session.get(RepairRecord, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Ремонт {record_id} не найден")
    before = snapshot(record)
    session.execute(
        sql_delete(ServiceItem).where(
            ServiceItem.parent_type == "repair", ServiceItem.parent_id == record.id
        )
    )
    delete_source_expense(session, "repair", record.id)
    session.delete(record)
    session.flush()
    record_audit(
        session, entity="repair", entity_id=record_id, action="delete", before=before, actor=actor
    )
    recalculate_current_odometer(session, vehicle)


# --------------------------------------------------------------------- schedules


def add_schedule(
    session: Session, vehicle_id: int, payload: ScheduleCreate, actor: str = "api"
) -> MaintenanceSchedule:
    vehicle = get_vehicle(session, vehicle_id)
    schedule = MaintenanceSchedule(
        vehicle_id=vehicle.id,
        **payload.model_dump(),
    )
    if schedule.interval_km is not None and schedule.last_odometer is None:
        schedule.last_odometer = vehicle.current_odometer
    if schedule.interval_months is not None and schedule.last_service_date is None:
        schedule.last_service_date = date.today()
    session.add(schedule)
    session.flush()
    audit_changes(session, schedule, entity="schedule", action="create", before=None, actor=actor)
    return schedule


def update_schedule(
    session: Session, vehicle_id: int, schedule_id: int, payload: ScheduleUpdate, actor: str = "api"
) -> MaintenanceSchedule:
    schedule = session.get(MaintenanceSchedule, schedule_id)
    if schedule is None or schedule.vehicle_id != vehicle_id:
        raise NotFoundError(f"Плановое обслуживание {schedule_id} не найдено")
    vehicle = get_vehicle(session, vehicle_id)
    before = snapshot(schedule)
    for key, value in payload.model_dump(exclude_unset=True).items():
        setattr(schedule, key, value)
    if schedule.interval_km is not None and schedule.last_odometer is None:
        schedule.last_odometer = vehicle.current_odometer
    if schedule.interval_months is not None and schedule.last_service_date is None:
        schedule.last_service_date = date.today()
    session.flush()
    audit_changes(session, schedule, entity="schedule", action="update", before=before, actor=actor)
    return schedule


def delete_schedule(
    session: Session, vehicle_id: int, schedule_id: int, actor: str = "api"
) -> None:
    schedule = session.get(MaintenanceSchedule, schedule_id)
    if schedule is None or schedule.vehicle_id != vehicle_id:
        raise NotFoundError(f"Плановое обслуживание {schedule_id} не найдено")
    before = snapshot(schedule)
    session.delete(schedule)
    session.flush()
    record_audit(
        session,
        entity="schedule",
        entity_id=schedule_id,
        action="delete",
        before=before,
        actor=actor,
    )


def list_schedules(
    session: Session, vehicle_id: int, *, include_inactive: bool = True
) -> list[MaintenanceSchedule]:
    get_vehicle(session, vehicle_id)
    stmt = select(MaintenanceSchedule).where(MaintenanceSchedule.vehicle_id == vehicle_id)
    if not include_inactive:
        stmt = stmt.where(MaintenanceSchedule.is_active.is_(True))
    return list(session.scalars(stmt.order_by(MaintenanceSchedule.id)).all())


def schedule_statuses(session: Session, vehicle_id: int, *, include_ok: bool = True) -> list[dict]:
    return vehicle_statuses(session, vehicle_id, include_ok=include_ok)


def schedule_status(session: Session, schedule: MaintenanceSchedule) -> dict:
    return evaluate_schedule(session, schedule)


__all__ = [
    "add_maintenance",
    "add_oil_change",
    "add_repair",
    "add_schedule",
    "delete_maintenance",
    "delete_oil_change",
    "delete_repair",
    "delete_schedule",
    "get_maintenance",
    "get_oil_status",
    "get_repair",
    "list_maintenance",
    "list_oil_changes",
    "list_repairs",
    "list_schedules",
    "schedule_statuses",
    "update_maintenance",
    "update_oil_change",
    "update_repair",
    "update_schedule",
]
