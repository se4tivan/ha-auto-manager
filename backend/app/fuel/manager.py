"""Fuel manager: refuelings, consumption and fuel statistics."""

from __future__ import annotations

from datetime import date, time
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.api.schemas.fuel import FuelCreate, FuelUpdate
from app.core.audit import audit_changes, snapshot
from app.core.exceptions import NotFoundError, ValidationError
from app.expenses.ledger import delete_source_expense, upsert_source_expense
from app.fuel.calculator import (
    aggregate_intervals,
    fuel_totals,
    full_tank_intervals,
)
from app.mileage.manager import add_for_event, last_odometer
from app.storage.models import FuelRecord, Vehicle
from app.utils.date_utils import Period, resolve_period
from app.utils.decimal_utils import consumption, cost_per_100km, cost_per_km, money, price
from app.vehicles.service import get_vehicle, recalculate_current_odometer


def _resolve_costs(
    *,
    liters: Decimal,
    price_per_liter: Decimal | None,
    total_cost: Decimal | None,
    fallback_price: Decimal | None = None,
    fallback_total: Decimal | None = None,
) -> tuple[Decimal, Decimal]:
    base_price = price_per_liter if price_per_liter is not None else fallback_price
    base_total = total_cost if total_cost is not None else fallback_total
    if base_price is None and base_total is None:
        raise ValidationError("Укажите цену за литр или общую стоимость")
    if base_price is None:
        assert base_total is not None
        base_price = base_total / liters
    if base_total is None:
        base_total = liters * base_price
    elif price_per_liter is not None:
        expected = money(liters * price_per_liter)
        if abs(expected - money(total_cost)) > Decimal("0.05"):
            raise ValidationError("Стоимость не соответствует количеству литров и цене за литр")
    final_price = price(base_price)
    final_total = money(liters * final_price)
    if total_cost is not None and abs(final_total - money(total_cost)) <= Decimal("0.05"):
        final_total = money(total_cost)
    return final_price, final_total


def add_fuel(
    session: Session, vehicle_id: int, payload: FuelCreate, actor: str = "api"
) -> FuelRecord:
    vehicle = get_vehicle(session, vehicle_id)
    previous = last_odometer(session, vehicle)
    if payload.odometer < previous and not payload.allow_decrease:
        raise ValidationError(
            "Пробег заправки меньше последнего подтверждённого пробега",
            details={"previous_odometer": float(previous)},
        )
    currency = (payload.currency or vehicle.currency).upper()
    record = FuelRecord(
        vehicle_id=vehicle.id,
        event_date=payload.event_date,
        event_time=payload.event_time,
        odometer=payload.odometer,
        liters=payload.liters,
        price_per_liter=price(payload.price_per_liter or 0),
        total_cost=money(payload.total_cost or 0),
        currency=currency,
        fuel_type=payload.fuel_type,
        station_id=payload.station_id,
        station_name=payload.station_name,
        is_full_tank=payload.is_full_tank,
        missed_previous=payload.missed_previous,
        note=payload.note,
    )
    session.add(record)
    session.flush()
    add_for_event(
        session,
        vehicle.id,
        event_date=payload.event_date,
        odometer=payload.odometer,
        source="fuel",
        note="Одометр при заправке",
    )
    upsert_source_expense(
        session,
        vehicle_id=vehicle.id,
        source_type="fuel",
        source_id=record.id,
        event_date=record.event_date,
        category="fuel",
        amount=record.total_cost,
        currency=record.currency,
        odometer=record.odometer,
        description=f"Заправка {record.liters} л",
    )
    recalculate_current_odometer(session, vehicle)
    audit_changes(session, record, entity="fuel", action="create", before=None, actor=actor)
    return record


def update_fuel(
    session: Session,
    vehicle_id: int,
    record_id: int,
    payload: FuelUpdate,
    actor: str = "api",
) -> FuelRecord:
    vehicle = get_vehicle(session, vehicle_id)
    record = session.get(FuelRecord, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Заправка {record_id} не найдена")
    before = snapshot(record)
    data = payload.model_dump(exclude_unset=True, exclude={"allow_decrease"})
    new_odometer = Decimal(data.get("odometer", record.odometer))
    if (
        new_odometer < last_odometer(session, vehicle)
        and not payload.allow_decrease
        and new_odometer != record.odometer
    ):
        raise ValidationError("Пробег не может быть меньше последнего подтверждённого")
    liters = Decimal(data.get("liters", record.liters))
    price_value = data.get("price_per_liter", None)
    total_value = data.get("total_cost", None)
    final_price, final_total = _resolve_costs(
        liters=liters,
        price_per_liter=price_value,
        total_cost=total_value,
        fallback_price=record.price_per_liter,
        fallback_total=record.total_cost,
    )
    for key, value in data.items():
        if key in {"price_per_liter", "total_cost"}:
            continue
        setattr(record, key, value)
    record.price_per_liter = final_price
    record.total_cost = final_total
    if payload.currency:
        record.currency = payload.currency.upper()
    session.flush()
    upsert_source_expense(
        session,
        vehicle_id=vehicle.id,
        source_type="fuel",
        source_id=record.id,
        event_date=record.event_date,
        category="fuel",
        amount=record.total_cost,
        currency=record.currency,
        odometer=record.odometer,
        description=f"Заправка {record.liters} л",
    )
    recalculate_current_odometer(session, vehicle)
    audit_changes(session, record, entity="fuel", action="update", before=before, actor=actor)
    return record


def delete_fuel(session: Session, vehicle_id: int, record_id: int, actor: str = "api") -> None:
    vehicle = get_vehicle(session, vehicle_id)
    record = session.get(FuelRecord, record_id)
    if record is None or record.vehicle_id != vehicle_id:
        raise NotFoundError(f"Заправка {record_id} не найдена")
    before = snapshot(record)
    delete_source_expense(session, "fuel", record.id)
    session.delete(record)
    session.flush()
    from app.core.audit import record_audit

    record_audit(
        session, entity="fuel", entity_id=record_id, action="delete", before=before, actor=actor
    )
    recalculate_current_odometer(session, vehicle)


def list_fuel(
    session: Session,
    vehicle_id: int,
    *,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = 200,
    offset: int = 0,
) -> tuple[list[FuelRecord], int]:
    get_vehicle(session, vehicle_id)
    stmt = select(FuelRecord).where(FuelRecord.vehicle_id == vehicle_id)
    if from_date:
        stmt = stmt.where(FuelRecord.event_date >= from_date)
    if to_date:
        stmt = stmt.where(FuelRecord.event_date <= to_date)
    total = session.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = session.scalars(
        stmt.order_by(FuelRecord.event_date.desc(), FuelRecord.id.desc())
        .limit(limit)
        .offset(offset)
    ).all()
    return list(rows), total


def _all_records(session: Session, vehicle_id: int) -> list[FuelRecord]:
    return list(
        session.scalars(
            select(FuelRecord)
            .where(FuelRecord.vehicle_id == vehicle_id)
            .order_by(FuelRecord.event_date, FuelRecord.id)
        ).all()
    )


def statistics(
    session: Session,
    vehicle_id: int,
    *,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    get_vehicle(session, vehicle_id)
    resolved: Period = resolve_period(period, from_date, to_date)
    all_records = _all_records(session, vehicle_id)
    period_records = [
        item
        for item in all_records
        if (resolved.start is None or item.event_date >= resolved.start)
        and (resolved.end is None or item.event_date <= resolved.end)
    ]
    totals = fuel_totals(period_records)
    intervals = full_tank_intervals(all_records)
    period_intervals = [
        item
        for item in intervals
        if (resolved.start is None or item.date >= resolved.start)
        and (resolved.end is None or item.date <= resolved.end)
    ]
    aggregate = aggregate_intervals(period_intervals)
    distance = totals["distance"]
    average_price = totals["average_price"]
    average_consumption = aggregate["average"]
    last_consumption = aggregate["last"]
    min_consumption = aggregate["min"]
    max_consumption = aggregate["max"]
    cost_100 = cost_per_100km(totals["total_cost"], distance) if distance > 0 else None
    cost_km_value = cost_per_km(totals["total_cost"], distance) if distance > 0 else None
    return {
        "vehicle_id": vehicle_id,
        "period": period,
        "total_liters": float(totals["total_liters"]),
        "total_cost": float(totals["total_cost"]),
        "average_price_per_liter": float(average_price) if average_price is not None else None,
        "average_consumption": float(average_consumption)
        if average_consumption is not None
        else None,
        "last_consumption": float(last_consumption) if last_consumption is not None else None,
        "min_consumption": float(min_consumption) if min_consumption is not None else None,
        "max_consumption": float(max_consumption) if max_consumption is not None else None,
        "cost_per_100km": float(cost_100) if cost_100 is not None else None,
        "cost_per_km": float(cost_km_value) if cost_km_value is not None else None,
        "refuelings_count": totals["count"],
        "distance": float(distance),
        "has_reliable_consumption": bool(aggregate["has_reliable"]),
        "method": "full_tank" if aggregate["has_reliable"] else "manual",
        "notes": []
        if aggregate["has_reliable"]
        else [
            "Недостаточно данных для точного расчёта: нужны две заправки до полного бака "
            "с корректными показаниями одометра."
        ],
        "records": [
            {
                "id": item.id,
                "date": item.event_date.isoformat(),
                "time": item.event_time.isoformat() if isinstance(item.event_time, time) else None,
                "odometer": float(item.odometer),
                "liters": float(item.liters),
                "price_per_liter": float(item.price_per_liter),
                "total_cost": float(item.total_cost),
                "currency": item.currency,
                "is_full_tank": item.is_full_tank,
                "station": item.station_name,
                "fuel_type": item.fuel_type,
                "consumption": next(
                    (
                        float(interval.consumption)
                        for interval in period_intervals
                        if interval.to_record_id == item.id
                    ),
                    None,
                ),
            }
            for item in period_records
        ],
        "intervals": [
            {
                "date": item.date.isoformat(),
                "from_odometer": float(item.from_odometer),
                "to_odometer": float(item.to_odometer),
                "distance": float(item.distance),
                "liters": float(item.liters),
                "consumption": float(item.consumption),
                "is_reliable": item.is_reliable,
            }
            for item in period_intervals
        ],
        "series": [
            {
                "date": item.date.isoformat(),
                "consumption": float(item.consumption),
                "reliable": item.is_reliable,
            }
            for item in period_intervals
        ],
    }


def calculate_consumption(liters: Decimal, distance: Decimal) -> Decimal | None:
    """Public helper used by tests and other modules."""

    return consumption(liters, distance)


def ensure_vehicle_exists(session: Session, vehicle_id: int) -> Vehicle:
    return get_vehicle(session, vehicle_id)
