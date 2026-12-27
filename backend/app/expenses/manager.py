"""Expense manager and cross-vehicle comparison."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas.expenses import ExpenseCreate, ExpenseUpdate
from app.core.app_settings import base_currency
from app.core.audit import audit_changes, record_audit, snapshot
from app.core.constants import EXPENSE_CATEGORIES
from app.core.exceptions import NotFoundError, ValidationError
from app.expenses.calculator import comparison_rows, summarize
from app.mileage.calculator import distance_in_period
from app.mileage.manager import add_for_event
from app.storage.models import ExpenseRecord, MileageRecord, Vehicle
from app.utils.date_utils import Period, resolve_period
from app.utils.decimal_utils import money
from app.vehicles.service import get_vehicle, recalculate_current_odometer


def list_expenses(
    session: Session,
    *,
    vehicle_id: int | None = None,
    category: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 200,
    offset: int = 0,
) -> tuple[list[ExpenseRecord], int]:
    stmt = select(ExpenseRecord)
    if vehicle_id is not None:
        get_vehicle(session, vehicle_id)
        stmt = stmt.where(ExpenseRecord.vehicle_id == vehicle_id)
    if category:
        stmt = stmt.where(ExpenseRecord.category == category)
    if from_date:
        stmt = stmt.where(ExpenseRecord.event_date >= from_date)
    if to_date:
        stmt = stmt.where(ExpenseRecord.event_date <= to_date)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(ExpenseRecord.event_date.desc(), ExpenseRecord.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(rows), total


def add_expense(
    session: Session, vehicle_id: int, payload: ExpenseCreate, actor: str = "api"
) -> ExpenseRecord:
    vehicle = get_vehicle(session, vehicle_id)
    if payload.category not in EXPENSE_CATEGORIES:
        raise ValidationError(
            "Неизвестная категория расхода",
            details={"allowed": list(EXPENSE_CATEGORIES)},
        )
    record = ExpenseRecord(
        vehicle_id=vehicle.id,
        event_date=payload.event_date,
        odometer=payload.odometer,
        category=payload.category,
        amount=money(payload.amount),
        currency=(payload.currency or vehicle.currency).upper(),
        description=payload.description,
        note=payload.note,
        source_type="manual",
        source_id=None,
    )
    session.add(record)
    session.flush()
    if payload.odometer is not None:
        add_for_event(
            session,
            vehicle.id,
            event_date=payload.event_date,
            odometer=payload.odometer,
            source="expense",
            note="Одометр при расходе",
        )
        recalculate_current_odometer(session, vehicle)
    audit_changes(session, record, entity="expense", action="create", before=None, actor=actor)
    return record


def get_expense(session: Session, record_id: int) -> ExpenseRecord:
    record = session.get(ExpenseRecord, record_id)
    if record is None:
        raise NotFoundError(f"Расход {record_id} не найден")
    return record


def update_expense(
    session: Session, record_id: int, payload: ExpenseUpdate, actor: str = "api"
) -> ExpenseRecord:
    record = get_expense(session, record_id)
    if record.source_type != "manual":
        raise ValidationError(
            "Этот расход создан автоматически из события. Изменяйте исходное событие.",
            details={"source_type": record.source_type, "source_id": record.source_id},
        )
    before = snapshot(record)
    data = payload.model_dump(exclude_unset=True)
    if "category" in data and data["category"] not in EXPENSE_CATEGORIES:
        raise ValidationError("Неизвестная категория расхода")
    for key, value in data.items():
        if key == "amount" and value is not None:
            value = money(value)
        if key == "currency" and value:
            value = value.upper()
        setattr(record, key, value)
    session.flush()
    audit_changes(session, record, entity="expense", action="update", before=before, actor=actor)
    return record


def delete_expense(session: Session, record_id: int, actor: str = "api") -> None:
    record = get_expense(session, record_id)
    if record.source_type != "manual":
        raise ValidationError(
            "Автоматический расход удаляется вместе с исходным событием",
            details={"source_type": record.source_type, "source_id": record.source_id},
        )
    before = snapshot(record)
    vehicle = session.get(Vehicle, record.vehicle_id)
    session.delete(record)
    session.flush()
    record_audit(
        session, entity="expense", entity_id=record_id, action="delete", before=before, actor=actor
    )
    if vehicle is not None:
        recalculate_current_odometer(session, vehicle)


def period_distance(session: Session, vehicle_id: int, period: Period) -> Decimal:
    vehicle = get_vehicle(session, vehicle_id)
    rows = session.execute(
        select(MileageRecord.event_date, MileageRecord.odometer)
        .where(MileageRecord.vehicle_id == vehicle_id)
        .order_by(MileageRecord.event_date, MileageRecord.id)
    ).all()
    points = [(row[0], Decimal(row[1])) for row in rows]
    return distance_in_period(points, period, vehicle.initial_odometer)


def summary(
    session: Session,
    *,
    vehicle_id: int | None = None,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    resolved = resolve_period(period, from_date, to_date)
    stmt = select(ExpenseRecord)
    if vehicle_id is not None:
        get_vehicle(session, vehicle_id)
        stmt = stmt.where(ExpenseRecord.vehicle_id == vehicle_id)
    rows = session.scalars(stmt).all()
    filtered = [
        row
        for row in rows
        if (resolved.start is None or row.event_date >= resolved.start)
        and (resolved.end is None or row.event_date <= resolved.end)
    ]
    if vehicle_id is not None:
        distance = period_distance(session, vehicle_id, resolved)
    else:
        vehicles = session.scalars(select(Vehicle).where(Vehicle.is_active.is_(True))).all()
        distance = sum(
            (period_distance(session, vehicle.id, resolved) for vehicle in vehicles),
            Decimal("0"),
        )
    return summarize(
        filtered,
        base_currency=base_currency(session),
        distance=distance,
        vehicle_id=vehicle_id,
        period=period,
    )


def compare_vehicles(
    session: Session,
    *,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    vehicle_ids: list[int] | None = None,
) -> list[dict]:
    from app.fuel.manager import statistics as fuel_stats
    from app.maintenance.reminders import oil_status
    from app.mileage.manager import statistics as mileage_stats
    from app.vehicles.service import list_vehicles

    if vehicle_ids:
        vehicles = [get_vehicle(session, vehicle_id) for vehicle_id in vehicle_ids]
    else:
        vehicles, _ = list_vehicles(session)
    rows: list[dict] = []
    for vehicle in vehicles:
        mileage = mileage_stats(
            session, vehicle.id, period=period, from_date=from_date, to_date=to_date
        )
        fuel = fuel_stats(session, vehicle.id, period=period, from_date=from_date, to_date=to_date)
        expenses = summary(
            session,
            vehicle_id=vehicle.id,
            period=period,
            from_date=from_date,
            to_date=to_date,
        )
        maintenance_cost = expenses["by_category"].get("maintenance", 0.0) + expenses[
            "by_category"
        ].get("oil", 0.0)
        repair_cost = expenses["by_category"].get("repair", 0.0) + expenses["by_category"].get(
            "parts", 0.0
        )
        month_count = max(1, (mileage["period_days"] or 30) / 30)
        rows.append(
            {
                "vehicle_id": vehicle.id,
                "name": vehicle.name,
                "current_odometer": mileage["current_odometer"],
                "period_distance": mileage["period_distance"],
                "period_days": mileage["period_days"],
                "refuelings_count": fuel["refuelings_count"],
                "total_liters": fuel["total_liters"],
                "fuel_cost": fuel["total_cost"],
                "average_consumption": fuel["average_consumption"],
                "average_price_per_liter": fuel["average_price_per_liter"],
                "cost_per_100km": fuel["cost_per_100km"],
                "maintenance_cost": float(maintenance_cost),
                "repair_cost": float(repair_cost),
                "total_expenses": expenses["total"],
                "average_monthly_expenses": round(expenses["total"] / month_count, 2),
                "cost_per_km": expenses["cost_per_km"],
                "currency": expenses["currency"],
                "fuel_data_reliable": fuel["has_reliable_consumption"],
                "oil_status": oil_status(session, vehicle.id)["status"],
            }
        )
    return comparison_rows(rows)
