"""Vehicle service tests."""

from __future__ import annotations

from decimal import Decimal

import pytest
from app.api.schemas.vehicles import VehicleCreate, VehicleUpdate
from app.core.exceptions import ConflictError, NotFoundError
from app.storage.models import AuditLog
from app.vehicles.service import (
    create_vehicle,
    deactivate_vehicle,
    get_vehicle,
    list_vehicles,
    update_vehicle,
)
from sqlalchemy import select


def test_seed_vehicles_have_no_invented_data(db) -> None:
    vehicles, total = list_vehicles(db)

    assert total == 2
    assert [vehicle.name for vehicle in vehicles] == [
        "Demo Car 1 (2020)",
        "Demo Car 2 (2021)",
    ]
    expected_fuel = {
        "Demo Car 1 (2020)": (Decimal("50"), "АИ95"),
        "Demo Car 2 (2021)": (Decimal("45"), "АИ92"),
    }
    for vehicle in vehicles:
        assert vehicle.vin is None
        assert vehicle.registration_number is None
        assert vehicle.engine_volume is None
        assert vehicle.transmission_type is None
        assert (vehicle.tank_capacity, vehicle.fuel_type) == expected_fuel[vehicle.name]
        assert vehicle.initial_odometer == Decimal("0")
        assert vehicle.current_odometer == Decimal("0")
        assert vehicle.currency == "EUR"


def test_update_vehicle_and_audit(db) -> None:
    vehicle = update_vehicle(
        db,
        1,
        VehicleUpdate(
            vin="TESTVIN0000000000",
            registration_number="TEST-001",
            engine_volume=Decimal("1.6"),
            engine_type="petrol",
            transmission_type="manual",
            tank_capacity=Decimal("55"),
            fuel_type="АИ95",
            currency="eur",
        ),
    )

    assert vehicle.engine_volume == Decimal("1.6")
    assert vehicle.tank_capacity == Decimal("55")
    assert vehicle.fuel_type == "АИ95"
    assert vehicle.currency == "eur"
    db.flush()
    audit = db.scalar(
        select(AuditLog).where(AuditLog.entity == "vehicle", AuditLog.action == "update")
    )
    assert audit is not None


def test_soft_delete_keeps_history(db) -> None:
    deactivate_vehicle(db, 1)

    active, total_active = list_vehicles(db)
    everything, total_all = list_vehicles(db, include_inactive=True)

    assert total_active == 1
    assert [vehicle.id for vehicle in active] == [2]
    assert total_all == 2
    assert len(everything) == 2
    assert get_vehicle(db, 1).is_active is False
    db.flush()
    audit = db.scalar(
        select(AuditLog).where(AuditLog.entity == "vehicle", AuditLog.action == "deactivate")
    )
    assert audit is not None


def test_create_vehicle_builds_name_and_rejects_duplicates(db) -> None:
    created = create_vehicle(
        db,
        VehicleCreate(make="Demo", model="Hatchback", year=2010, initial_odometer=100),
    )

    assert created.name == "Demo Hatchback (2010)"
    assert created.current_odometer == Decimal("100")

    with pytest.raises(ConflictError):
        create_vehicle(db, VehicleCreate(name="Demo Hatchback (2010)"))


def test_get_missing_vehicle(db) -> None:
    with pytest.raises(NotFoundError):
        get_vehicle(db, 9999)
