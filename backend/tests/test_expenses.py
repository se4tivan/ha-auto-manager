"""Expense ledger and comparison tests."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from app.api.schemas.expenses import ExpenseCreate, ExpenseUpdate
from app.api.schemas.mileage import MileageCreate
from app.core.exceptions import ValidationError
from app.expenses.manager import (
    add_expense,
    compare_vehicles,
    delete_expense,
    summary,
    update_expense,
)
from app.mileage.manager import add_record


def test_manual_expense_lifecycle(db) -> None:
    record = add_expense(
        db,
        1,
        ExpenseCreate(
            event_date=date(2024, 4, 1),
            category="insurance",
            amount=Decimal("300"),
            description="ОСАГО",
        ),
    )

    assert summary(db, vehicle_id=1, period="all")["total"] == 300.0

    update_expense(db, record.id, ExpenseUpdate(amount=Decimal("320")))
    assert summary(db, vehicle_id=1, period="all")["total"] == 320.0

    delete_expense(db, record.id)
    assert summary(db, vehicle_id=1, period="all")["total"] == 0.0


def test_auto_expense_cannot_be_edited_directly(db) -> None:
    from app.api.schemas.fuel import FuelCreate
    from app.fuel.manager import add_fuel

    add_fuel(
        db,
        1,
        FuelCreate(
            odometer=Decimal("1000"),
            liters=Decimal("10"),
            total_cost=Decimal("20"),
        ),
    )
    from app.storage.models import ExpenseRecord
    from sqlalchemy import select

    auto = db.scalar(select(ExpenseRecord).where(ExpenseRecord.source_type == "fuel"))
    assert auto is not None

    with pytest.raises(ValidationError):
        update_expense(db, auto.id, ExpenseUpdate(amount=Decimal("1")))
    with pytest.raises(ValidationError):
        delete_expense(db, auto.id)


def test_cost_per_km_and_comparison(db) -> None:
    add_record(db, 1, MileageCreate(odometer=Decimal("1000"), event_date=date(2024, 1, 1)))
    add_record(db, 1, MileageCreate(odometer=Decimal("2000"), event_date=date(2024, 2, 1)))
    add_expense(
        db,
        1,
        ExpenseCreate(
            event_date=date(2024, 2, 1),
            category="parking",
            amount=Decimal("100"),
        ),
    )

    summary_data = summary(db, vehicle_id=1, period="all")
    rows = compare_vehicles(db, period="all")

    assert summary_data["cost_per_km"] == 0.1
    assert len(rows) == 2
    assert rows[0]["vehicle_id"] == 1
    assert rows[1]["vehicle_id"] == 2
    assert rows[1]["total_expenses"] == 0.0


def test_unknown_category_is_rejected(db) -> None:
    with pytest.raises(ValidationError):
        add_expense(
            db,
            1,
            ExpenseCreate(category="spaceship", amount=Decimal("1")),
        )
