"""Mileage tracking tests."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

import pytest
from app.api.schemas.mileage import MileageCreate
from app.core.exceptions import ValidationError
from app.mileage.manager import add_record, list_records, statistics


def test_add_readings_and_distance(db) -> None:
    add_record(db, 1, MileageCreate(odometer=Decimal("1000"), event_date=date(2024, 1, 1)))
    add_record(db, 1, MileageCreate(odometer=Decimal("1500"), event_date=date(2024, 2, 1)))

    rows, total = list_records(db, 1)
    stats = statistics(db, 1, period="all")

    assert total == 2
    assert [row.source for row in rows] == ["manual", "manual"]
    assert stats["current_odometer"] == 1500.0
    assert stats["period_distance"] == 500.0
    assert stats["readings_count"] == 2
    assert stats["last_reading_date"] == "2024-02-01"
    assert stats["average_daily"] is not None


def test_odometer_cannot_decrease_without_confirmation(db) -> None:
    add_record(db, 1, MileageCreate(odometer=Decimal("1000")))

    with pytest.raises(ValidationError):
        add_record(db, 1, MileageCreate(odometer=Decimal("900")))

    record, warnings = add_record(
        db,
        1,
        MileageCreate(odometer=Decimal("900"), allow_decrease=True),
    )

    assert record is not None
    assert warnings
    assert "уменьшен" in warnings[0]


def test_period_distance_uses_previous_reading_as_baseline(db) -> None:
    add_record(db, 1, MileageCreate(odometer=Decimal("1000"), event_date=date(2024, 1, 1)))
    add_record(db, 1, MileageCreate(odometer=Decimal("1400"), event_date=date(2024, 2, 10)))
    add_record(db, 1, MileageCreate(odometer=Decimal("1800"), event_date=date(2024, 3, 10)))

    stats = statistics(
        db, 1, period="custom", from_date=date(2024, 2, 1), to_date=date(2024, 2, 29)
    )

    assert stats["period_distance"] == 400.0
