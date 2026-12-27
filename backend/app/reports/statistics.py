"""Statistics and comparison engine."""

from __future__ import annotations

from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.app_settings import base_currency
from app.expenses.manager import compare_vehicles, summary
from app.fuel.manager import statistics as fuel_statistics
from app.maintenance.reminders import all_due, oil_status, vehicle_statuses
from app.mileage.manager import statistics as mileage_statistics
from app.storage.models import (
    AuditLog,
    FuelRecord,
    MaintenanceRecord,
    OilChange,
    RepairRecord,
)
from app.vehicles.service import list_vehicles

DUE_WEIGHT = {"overdue": 0, "due_soon": 1, "ok": 2, "no_data": 3, "no_interval": 4}


def _latest(session: Session, model, vehicle_id: int):
    return session.scalar(
        select(model)
        .where(model.vehicle_id == vehicle_id)
        .order_by(model.event_date.desc(), model.id.desc())
        .limit(1)
    )


def _next_maintenance(statuses: list[dict]) -> dict | None:
    active = [item for item in statuses if item["status"] in {"overdue", "due_soon"}]
    if not active:
        return None
    active.sort(
        key=lambda item: (
            DUE_WEIGHT.get(item["status"], 9),
            item["due_date"] or date.max,
            item["due_odometer"] or Decimal("999999999"),
        )
    )
    best = active[0]
    return {
        "title": best["title"],
        "status": best["status"],
        "due_date": best["due_date"].isoformat() if best["due_date"] else None,
        "due_odometer": float(best["due_odometer"]) if best["due_odometer"] is not None else None,
        "remaining_km": float(best["remaining_km"]) if best["remaining_km"] is not None else None,
        "remaining_days": best["remaining_days"],
        "message": best["message"],
    }


def vehicle_statistics(
    session: Session,
    vehicle_id: int,
    *,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    from app.vehicles.service import get_vehicle

    vehicle = get_vehicle(session, vehicle_id)
    mileage = mileage_statistics(
        session, vehicle_id, period=period, from_date=from_date, to_date=to_date
    )
    fuel = fuel_statistics(session, vehicle_id, period=period, from_date=from_date, to_date=to_date)
    expenses = summary(
        session, vehicle_id=vehicle_id, period=period, from_date=from_date, to_date=to_date
    )
    statuses = vehicle_statuses(session, vehicle_id, include_ok=True)
    last_oil = _latest(session, OilChange, vehicle_id)
    last_maintenance = _latest(session, MaintenanceRecord, vehicle_id)
    last_repair = _latest(session, RepairRecord, vehicle_id)
    last_fuel = _latest(session, FuelRecord, vehicle_id)
    oil = oil_status(session, vehicle_id)
    upcoming = _next_maintenance(statuses)
    return {
        "vehicle": {
            "id": vehicle.id,
            "name": vehicle.name,
            "make": vehicle.make,
            "model": vehicle.model,
            "year": vehicle.year,
            "current_odometer": float(vehicle.current_odometer),
            "initial_odometer": float(vehicle.initial_odometer),
            "currency": vehicle.currency,
            "tank_capacity": float(vehicle.tank_capacity)
            if vehicle.tank_capacity is not None
            else None,
            "fuel_type": vehicle.fuel_type,
            "is_active": vehicle.is_active,
        },
        "mileage": mileage,
        "fuel": fuel,
        "expenses": expenses,
        "maintenance": {
            "last_oil_change": {
                "date": last_oil.event_date.isoformat() if last_oil else None,
                "odometer": float(last_oil.odometer) if last_oil else None,
                "total_cost": float(last_oil.total_cost) if last_oil else None,
                "next_odometer": float(last_oil.next_odometer)
                if last_oil and last_oil.next_odometer is not None
                else None,
                "next_date": last_oil.next_date.isoformat()
                if last_oil and last_oil.next_date
                else None,
            }
            if last_oil
            else None,
            "oil_status": oil,
            "last_maintenance": {
                "title": last_maintenance.title,
                "date": last_maintenance.event_date.isoformat(),
                "odometer": float(last_maintenance.odometer),
                "total_cost": float(last_maintenance.total_cost),
            }
            if last_maintenance
            else None,
            "last_repair": {
                "title": last_repair.title,
                "date": last_repair.event_date.isoformat(),
                "odometer": float(last_repair.odometer),
                "total_cost": float(last_repair.total_cost),
            }
            if last_repair
            else None,
            "next_maintenance": upcoming,
            "schedules_count": len(statuses),
        },
        "last_refueling": {
            "date": last_fuel.event_date.isoformat(),
            "odometer": float(last_fuel.odometer),
            "liters": float(last_fuel.liters),
            "total_cost": float(last_fuel.total_cost),
            "currency": last_fuel.currency,
            "station": last_fuel.station_name,
        }
        if last_fuel
        else None,
        "reminders": [
            {
                "title": item["title"],
                "status": item["status"],
                "message": item["message"],
                "due_date": item["due_date"].isoformat() if item["due_date"] else None,
                "due_odometer": float(item["due_odometer"])
                if item["due_odometer"] is not None
                else None,
                "remaining_km": float(item["remaining_km"])
                if item["remaining_km"] is not None
                else None,
                "remaining_days": item["remaining_days"],
            }
            for item in statuses
        ],
        "generated_at": datetime.now(UTC).isoformat(),
    }


def family_statistics(
    session: Session,
    *,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
) -> dict:
    vehicles, _ = list_vehicles(session)
    per_vehicle = []
    for vehicle in vehicles:
        stats = vehicle_statistics(
            session, vehicle.id, period=period, from_date=from_date, to_date=to_date
        )
        per_vehicle.append(
            {
                "vehicle_id": vehicle.id,
                "name": vehicle.name,
                "current_odometer": stats["vehicle"]["current_odometer"],
                "currency": stats["vehicle"]["currency"],
                "tank_capacity": stats["vehicle"]["tank_capacity"],
                "fuel_type": stats["vehicle"]["fuel_type"],
                "fuel": stats["fuel"],
                "expenses": stats["expenses"],
                "mileage": stats["mileage"],
                "maintenance": stats["maintenance"],
                "last_refueling": stats["last_refueling"],
            }
        )
    family_expenses = summary(session, period=period, from_date=from_date, to_date=to_date)
    comparison = compare_vehicles(session, period=period, from_date=from_date, to_date=to_date)
    due = all_due(session, include_soon=True)
    total_mileage = sum((Decimal(row["current_odometer"]) for row in per_vehicle), Decimal("0"))
    period_distance = sum(
        (Decimal(str(row["mileage"]["period_distance"])) for row in per_vehicle),
        Decimal("0"),
    )
    fuel_cost = sum((Decimal(str(row["fuel"]["total_cost"])) for row in per_vehicle), Decimal("0"))
    maintenance_cost = sum(
        (
            Decimal(str(row["expenses"]["by_category"].get("maintenance", 0)))
            + Decimal(str(row["expenses"]["by_category"].get("oil", 0)))
            for row in per_vehicle
        ),
        Decimal("0"),
    )
    repair_cost = sum(
        (
            Decimal(str(row["expenses"]["by_category"].get("repair", 0)))
            + Decimal(str(row["expenses"]["by_category"].get("parts", 0)))
            for row in per_vehicle
        ),
        Decimal("0"),
    )
    return {
        "vehicles": per_vehicle,
        "totals": {
            "vehicles_count": len(vehicles),
            "total_mileage": float(total_mileage),
            "period_distance": float(period_distance),
            "total_expenses": family_expenses["total"],
            "fuel_cost": float(fuel_cost),
            "maintenance_cost": float(maintenance_cost),
            "repair_cost": float(repair_cost),
            "currency": family_expenses["currency"],
            "mixed_currency": family_expenses["mixed_currency"],
            "expenses_count": family_expenses["expense_count"],
        },
        "comparison": comparison,
        "expenses": family_expenses,
        "reminders": [
            {
                "vehicle_id": item["vehicle_id"],
                "title": item["title"],
                "status": item["status"],
                "message": item["message"],
                "due_date": item["due_date"].isoformat() if item["due_date"] else None,
                "due_odometer": float(item["due_odometer"])
                if item["due_odometer"] is not None
                else None,
            }
            for item in due
        ],
        "generated_at": datetime.now(UTC).isoformat(),
    }


def overview(session: Session) -> dict:
    vehicles, _ = list_vehicles(session)
    total_mileage = sum((Decimal(v.current_odometer) for v in vehicles), Decimal("0"))
    all_time = summary(session, period="all")
    month = summary(session, period="month")
    return {
        "vehicles_count": len(vehicles),
        "total_mileage": float(total_mileage),
        "total_expenses": all_time["total"],
        "monthly_expenses": month["total"],
        "currency": base_currency(session),
        "mixed_currency": all_time["mixed_currency"],
    }


def audit_entries(
    session: Session, *, limit: int = 100, offset: int = 0
) -> tuple[list[AuditLog], int]:
    total = session.scalar(select(func.count()).select_from(AuditLog)) or 0
    rows = session.scalars(
        select(AuditLog).order_by(AuditLog.id.desc()).limit(limit).offset(offset)
    ).all()
    return list(rows), total
