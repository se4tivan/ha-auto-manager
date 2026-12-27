"""Maintenance reminder engine."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.storage.models import (
    MaintenanceReminder,
    MaintenanceSchedule,
    OilChange,
    Vehicle,
)
from app.utils.date_utils import add_months, days_between
from app.vehicles.service import get_vehicle


def evaluate_schedule(
    session: Session,
    schedule: MaintenanceSchedule,
    vehicle: Vehicle | None = None,
    *,
    on_date: date | None = None,
) -> dict:
    vehicle = vehicle or get_vehicle(session, schedule.vehicle_id)
    today = on_date or date.today()
    last_odometer = (
        Decimal(schedule.last_odometer)
        if schedule.last_odometer is not None
        else Decimal(vehicle.current_odometer)
    )
    base_date = schedule.last_service_date or today

    due_odometer: Decimal | None = None
    if schedule.specific_odometer is not None:
        due_odometer = Decimal(schedule.specific_odometer)
    elif schedule.interval_km is not None:
        due_odometer = last_odometer + Decimal(schedule.interval_km)

    due_date: date | None = None
    if schedule.specific_date is not None:
        due_date = schedule.specific_date
    elif schedule.interval_months is not None:
        due_date = add_months(base_date, schedule.interval_months)

    remaining_km: Decimal | None = None
    if due_odometer is not None:
        remaining_km = due_odometer - Decimal(vehicle.current_odometer)

    remaining_days: int | None = None
    if due_date is not None:
        remaining_days = days_between(today, due_date)

    overdue_reasons: list[str] = []
    soon_reasons: list[str] = []
    if remaining_km is not None:
        if remaining_km <= 0:
            overdue_reasons.append(f"пробег превышен на {abs(remaining_km):.0f} км")
        elif remaining_km <= Decimal(schedule.remind_before_km):
            soon_reasons.append(f"осталось {remaining_km:.0f} км")
    if remaining_days is not None:
        if remaining_days < 0:
            overdue_reasons.append(f"просрочено на {abs(remaining_days)} дн.")
        elif remaining_days <= schedule.remind_before_days:
            soon_reasons.append(f"осталось {remaining_days} дн.")

    if overdue_reasons:
        status = "overdue"
        message = f"{schedule.title}: обслуживание просрочено ({'; '.join(overdue_reasons)})"
    elif soon_reasons:
        status = "due_soon"
        message = f"{schedule.title}: скоро обслуживание ({'; '.join(soon_reasons)})"
    else:
        status = "ok"
        message = f"{schedule.title}: всё в порядке"

    return {
        "schedule_id": schedule.id,
        "vehicle_id": schedule.vehicle_id,
        "title": schedule.title,
        "category": schedule.category,
        "status": status,
        "due_date": due_date,
        "due_odometer": due_odometer,
        "remaining_km": remaining_km,
        "remaining_days": remaining_days,
        "message": message,
        "schedule": schedule,
    }


def vehicle_statuses(session: Session, vehicle_id: int, *, include_ok: bool = True) -> list[dict]:
    vehicle = get_vehicle(session, vehicle_id)
    schedules = session.scalars(
        select(MaintenanceSchedule)
        .where(
            MaintenanceSchedule.vehicle_id == vehicle_id,
            MaintenanceSchedule.is_active.is_(True),
        )
        .order_by(MaintenanceSchedule.id)
    ).all()
    result = [evaluate_schedule(session, item, vehicle) for item in schedules]
    if not include_ok:
        result = [item for item in result if item["status"] != "ok"]
    return result


def all_due(session: Session, *, include_soon: bool = True) -> list[dict]:
    vehicles = session.scalars(select(Vehicle).where(Vehicle.is_active.is_(True))).all()
    result: list[dict] = []
    for vehicle in vehicles:
        for item in vehicle_statuses(session, vehicle.id):
            if item["status"] == "overdue" or (include_soon and item["status"] == "due_soon"):
                result.append(item)
    result.sort(key=lambda item: (item["status"] != "overdue", item["due_date"] or date.max))
    return result


def oil_status(session: Session, vehicle_id: int, *, on_date: date | None = None) -> dict:
    """Status of the latest oil change interval."""

    vehicle = get_vehicle(session, vehicle_id)
    latest = session.scalar(
        select(OilChange)
        .where(OilChange.vehicle_id == vehicle_id)
        .order_by(OilChange.event_date.desc(), OilChange.id.desc())
        .limit(1)
    )
    if latest is None:
        return {
            "status": "no_data",
            "due_date": None,
            "due_odometer": None,
            "remaining_km": None,
            "remaining_days": None,
            "last_change_date": None,
            "last_odometer": None,
            "message": "Замена масла ещё не записывалась",
        }
    today = on_date or date.today()
    due_odometer = latest.next_odometer
    due_date = latest.next_date
    remaining_km = (
        Decimal(due_odometer) - Decimal(vehicle.current_odometer)
        if due_odometer is not None
        else None
    )
    remaining_days = days_between(today, due_date) if due_date is not None else None
    if remaining_km is None and remaining_days is None:
        status = "no_interval"
        message = "Интервал следующей замены не задан"
    elif (remaining_km is not None and remaining_km <= 0) or (
        remaining_days is not None and remaining_days < 0
    ):
        status = "overdue"
        message = "Замена масла просрочена"
    elif (remaining_km is not None and remaining_km <= 500) or (
        remaining_days is not None and remaining_days <= 30
    ):
        status = "due_soon"
        message = "Скоро замена масла"
    else:
        status = "ok"
        message = "Всё в порядке"
    return {
        "status": status,
        "due_date": due_date.isoformat() if due_date else None,
        "due_odometer": float(due_odometer) if due_odometer is not None else None,
        "remaining_km": float(remaining_km) if remaining_km is not None else None,
        "remaining_days": remaining_days,
        "last_change_date": latest.event_date.isoformat(),
        "last_odometer": float(latest.odometer),
        "message": message,
    }


def sync_reminders(session: Session) -> list[MaintenanceReminder]:
    """Persist due reminders, keeping one active row per schedule."""

    from datetime import UTC, datetime

    created: list[MaintenanceReminder] = []
    for item in all_due(session, include_soon=True):
        schedule: MaintenanceSchedule = item["schedule"]
        reminder = session.scalar(
            select(MaintenanceReminder)
            .where(
                MaintenanceReminder.schedule_id == schedule.id,
                MaintenanceReminder.status.in_(["pending", "notified"]),
            )
            .order_by(MaintenanceReminder.id.desc())
        )
        if reminder is None:
            reminder = MaintenanceReminder(
                vehicle_id=schedule.vehicle_id,
                schedule_id=schedule.id,
                title=schedule.title,
                status="pending",
                due_date=item["due_date"],
                due_odometer=item["due_odometer"],
                message=item["message"],
            )
            session.add(reminder)
            created.append(reminder)
        else:
            reminder.due_date = item["due_date"]
            reminder.due_odometer = item["due_odometer"]
            reminder.message = item["message"]
            reminder.status = "pending"
        if item["status"] == "overdue" and reminder.notified_at is None:
            reminder.notified_at = datetime.now(UTC)
    session.flush()
    return created


def dismiss_reminder(session: Session, reminder_id: int) -> MaintenanceReminder:
    from app.core.exceptions import NotFoundError

    reminder = session.get(MaintenanceReminder, reminder_id)
    if reminder is None:
        raise NotFoundError(f"Напоминание {reminder_id} не найдено")
    reminder.status = "dismissed"
    session.flush()
    return reminder
