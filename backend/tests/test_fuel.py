"""Fuel, consumption and cost tests."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from app.api.schemas.fuel import FuelCreate
from app.expenses.manager import summary
from app.fuel.manager import add_fuel, statistics
from pydantic import ValidationError as PydanticValidationError


def test_full_tank_consumption_and_ledger(db) -> None:
    add_fuel(
        db,
        1,
        FuelCreate(
            event_date=date(2024, 1, 10),
            odometer=Decimal("1000"),
            liters=Decimal("40"),
            price_per_liter=Decimal("2"),
            is_full_tank=True,
            station_name="Test",
        ),
    )
    add_fuel(
        db,
        1,
        FuelCreate(
            event_date=date(2024, 2, 10),
            odometer=Decimal("1500"),
            liters=Decimal("40"),
            price_per_liter=Decimal("2"),
            is_full_tank=True,
        ),
    )

    stats = statistics(db, 1, period="all")
    expenses = summary(db, vehicle_id=1, period="all")

    assert stats["refuelings_count"] == 2
    assert stats["total_liters"] == 80.0
    assert stats["total_cost"] == 160.0
    assert stats["average_consumption"] == 8.0
    assert stats["last_consumption"] == 8.0
    assert stats["has_reliable_consumption"] is True
    assert stats["method"] == "full_tank"
    assert expenses["total"] == 160.0
    assert expenses["expense_count"] == 2
    assert expenses["by_category"]["fuel"] == 160.0


def test_manual_method_is_reported_as_unreliable(db) -> None:
    add_fuel(
        db,
        1,
        FuelCreate(
            odometer=Decimal("1000"),
            liters=Decimal("30"),
            total_cost=Decimal("60"),
            is_full_tank=False,
        ),
    )
    add_fuel(
        db,
        1,
        FuelCreate(
            odometer=Decimal("1400"),
            liters=Decimal("28"),
            total_cost=Decimal("56"),
            is_full_tank=False,
        ),
    )

    stats = statistics(db, 1, period="all")

    assert stats["has_reliable_consumption"] is False
    assert stats["average_consumption"] is None
    assert stats["notes"]


def test_total_cost_is_derived_from_price(db) -> None:
    record = add_fuel(
        db,
        1,
        FuelCreate(
            odometer=Decimal("100"),
            liters=Decimal("10"),
            price_per_liter=Decimal("1.5"),
        ),
    )

    assert record.total_cost == Decimal("15.00")
    assert record.price_per_liter == Decimal("1.5000")


def test_mismatched_cost_is_rejected() -> None:
    with pytest.raises(PydanticValidationError):
        FuelCreate(
            odometer=Decimal("100"),
            liters=Decimal("10"),
            price_per_liter=Decimal("2"),
            total_cost=Decimal("999"),
        )
