"""Oil, maintenance, repairs, schedules and reminders."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

from app.api.schemas.maintenance import (
    MaintenanceCreate,
    OilChangeCreate,
    RepairCreate,
    ScheduleCreate,
)
from app.api.schemas.mileage import MileageCreate
from app.expenses.manager import summary
from app.maintenance.manager import (
    add_maintenance,
    add_oil_change,
    add_repair,
    add_schedule,
    delete_oil_change,
    list_maintenance,
    list_repairs,
)
from app.maintenance.reminders import all_due, oil_status, vehicle_statuses
from app.mileage.manager import add_record
from app.storage.models import ExpenseRecord
from sqlalchemy import select


def test_oil_change_interval_and_status(db) -> None:
    add_record(db, 1, MileageCreate(odometer=Decimal("10000"), event_date=date(2024, 1, 1)))
    record = add_oil_change(
        db,
        1,
        OilChangeCreate(
            event_date=date(2024, 1, 2),
            odometer=Decimal("10000"),
            oil_cost=Decimal("40"),
            filter_cost=Decimal("10"),
            labor_cost=Decimal("20"),
            interval_km=Decimal("10000"),
            brand="TestOil",
        ),
    )

    assert record.total_cost == Decimal("70.00")
    assert record.next_odometer == Decimal("20000.0")
    assert oil_status(db, 1)["status"] == "ok"

    add_record(db, 1, MileageCreate(odometer=Decimal("19700")))
    assert oil_status(db, 1)["status"] == "due_soon"

    add_record(db, 1, MileageCreate(odometer=Decimal("20500")))
    assert oil_status(db, 1)["status"] == "overdue"

    expenses = summary(db, vehicle_id=1, period="all")
    assert expenses["by_category"]["oil"] == 70.0

    delete_oil_change(db, 1, record.id)
    assert db.scalar(select(ExpenseRecord).where(ExpenseRecord.source_type == "oil")) is None
    assert oil_status(db, 1)["status"] == "no_data"


def test_maintenance_creates_mileage_and_expense(db) -> None:
    record = add_maintenance(
        db,
        1,
        MaintenanceCreate(
            title="Замена воздушного фильтра",
            category="maintenance",
            event_date=date(2024, 3, 1),
            odometer=Decimal("12000"),
            parts_cost=Decimal("25"),
            labor_cost=Decimal("15"),
        ),
    )

    rows, total = list_maintenance(db, 1)
    expenses = summary(db, vehicle_id=1, period="all")

    assert total == 1
    assert rows[0].id == record.id
    assert record.total_cost == Decimal("40.00")
    assert expenses["by_category"]["maintenance"] == 40.0
    assert expenses["expense_count"] == 1


def test_repair_and_schedule_reminder(db) -> None:
    repair = add_repair(
        db,
        1,
        RepairCreate(
            title="Замена тормозных колодок",
            event_date=date(2024, 3, 1),
            odometer=Decimal("20000"),
            parts_cost=Decimal("80"),
            labor_cost=Decimal("40"),
            description="Передняя ось",
        ),
    )
    assert repair.description == "Передняя ось"
    assert list_repairs(db, 1)[1] == 1

    add_schedule(
        db,
        1,
        ScheduleCreate(
            title="Замена ремня ГРМ",
            interval_km=Decimal("1000"),
            remind_before_km=Decimal("500"),
            remind_before_days=30,
        ),
    )
    statuses = vehicle_statuses(db, 1)
    assert statuses[0]["status"] == "ok"

    add_record(db, 1, MileageCreate(odometer=Decimal("20600")))
    due = all_due(db, include_soon=True)
    assert any(item["title"] == "Замена ремня ГРМ" for item in due)


def test_oil_due_soon_by_date(db) -> None:
    add_oil_change(
        db,
        1,
        OilChangeCreate(
            event_date=date.today() - timedelta(days=10),
            odometer=Decimal("0"),
            interval_months=1,
        ),
    )

    status = oil_status(db, 1)
    assert status["status"] in {"due_soon", "ok"}
    assert status["due_date"] is not None
