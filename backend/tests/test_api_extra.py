"""Extra API coverage for routes not fully exercised by the main smoke tests."""

from __future__ import annotations

from datetime import date


def _seed_auris(client) -> None:
    client.post(
        "/api/v1/vehicles/1/mileage",
        json={"odometer": 1000, "event_date": "2024-01-01"},
    )
    client.post(
        "/api/v1/vehicles/1/fuel",
        json={
            "odometer": 1000,
            "liters": 40,
            "price_per_liter": 2,
            "event_date": "2024-01-10",
            "is_full_tank": True,
        },
    )
    client.post(
        "/api/v1/vehicles/1/fuel",
        json={
            "odometer": 1500,
            "liters": 40,
            "price_per_liter": 2,
            "event_date": "2024-02-10",
            "is_full_tank": True,
        },
    )


def test_mileage_update_and_vehicle_family_endpoints(client) -> None:
    created = client.post(
        "/api/v1/vehicles/1/mileage",
        json={"odometer": 1111, "event_date": "2024-03-01", "source": "manual"},
    )
    assert created.status_code == 201
    record_id = created.json()["record"]["id"]

    updated = client.patch(
        f"/api/v1/vehicles/1/mileage/{record_id}",
        json={"note": "скорректировано"},
    )
    assert updated.status_code == 200
    assert updated.json()["note"] == "скорректировано"

    by_vehicle = client.get("/api/v1/vehicles/1/mileage")
    assert by_vehicle.status_code == 200
    assert by_vehicle.json()["total"] >= 1

    family_expenses = client.get("/api/v1/family/expenses")
    assert family_expenses.status_code == 200
    payload = family_expenses.json()
    assert payload["total"] == 0.0
    assert "by_category" in payload


def test_fuel_maintenance_repair_routes(client) -> None:
    _seed_auris(client)

    fuel_list = client.get("/api/v1/vehicles/1/fuel")
    assert fuel_list.status_code == 200
    assert fuel_list.json()["total"] == 2

    oil = client.post(
        "/api/v1/vehicles/1/oil",
        json={
            "event_date": "2024-02-15",
            "odometer": 1500,
            "oil_cost": 40,
            "filter_cost": 10,
            "labor_cost": 20,
            "interval_km": 10000,
            "brand": "TestOil",
        },
    )
    assert oil.status_code == 201
    assert oil.json()["next_odometer"] == 11500.0

    oil_list = client.get("/api/v1/vehicles/1/oil")
    assert oil_list.status_code == 200
    assert oil_list.json()["total"] == 1

    maintenance = client.post(
        "/api/v1/vehicles/1/maintenance",
        json={
            "title": "ТО-1",
            "event_date": "2024-02-20",
            "odometer": 1500,
            "parts_cost": 30,
            "labor_cost": 10,
        },
    )
    assert maintenance.status_code == 201
    maint_id = maintenance.json()["id"]

    maint_list = client.get("/api/v1/vehicles/1/maintenance")
    assert maint_list.status_code == 200
    assert maint_list.json()["total"] == 1

    maint_update = client.patch(
        f"/api/v1/vehicles/1/maintenance/{maint_id}",
        json={"note": "после проверки"},
    )
    assert maint_update.status_code == 200
    assert maint_update.json()["note"] == "после проверки"

    repair = client.post(
        "/api/v1/vehicles/1/repairs",
        json={
            "title": "Ремонт подвески",
            "event_date": "2024-02-25",
            "odometer": 1500,
            "parts_cost": 100,
            "labor_cost": 50,
        },
    )
    assert repair.status_code == 201
    repair_id = repair.json()["id"]

    repair_list = client.get("/api/v1/vehicles/1/repairs")
    assert repair_list.status_code == 200
    assert repair_list.json()["total"] == 1

    repair_update = client.patch(
        f"/api/v1/vehicles/1/repairs/{repair_id}",
        json={"description": "заменены стойки"},
    )
    assert repair_update.status_code == 200
    assert repair_update.json()["description"] == "заменены стойки"


def test_reminders_schedules_and_backup_verify_route(client) -> None:
    client.post("/api/v1/vehicles/1/mileage", json={"odometer": 10000, "event_date": "2024-01-01"})
    schedule = client.post(
        "/api/v1/vehicles/1/schedules",
        json={
            "title": "Проверка тормозов",
            "interval_km": 1000,
            "remind_before_km": 500,
        },
    )
    assert schedule.status_code == 201
    schedule_id = schedule.json()["id"]

    schedules = client.get("/api/v1/vehicles/1/schedules")
    assert schedules.status_code == 200
    assert any(item["id"] == schedule_id for item in schedules.json())

    reminders = client.get("/api/v1/family/reminders?include_soon=true")
    assert reminders.status_code == 200
    assert isinstance(reminders.json(), list)

    vehicle_reminders = client.get("/api/v1/vehicles/1/reminders")
    assert vehicle_reminders.status_code == 200

    deleted = client.delete(f"/api/v1/vehicles/1/schedules/{schedule_id}")
    assert deleted.status_code == 200

    backup = client.post("/api/v1/backup")
    assert backup.status_code == 201
    name = backup.json()["filename"]

    verified = client.post(f"/api/v1/backup/verify/{name}")
    assert verified.status_code == 200
    assert verified.json()["valid"] is True


def test_expense_update_delete_routes(client) -> None:
    created = client.post(
        "/api/v1/vehicles/1/expenses",
        json={"category": "parking", "amount": 10, "event_date": date.today().isoformat()},
    )
    assert created.status_code == 201
    expense_id = created.json()["id"]

    listed = client.get("/api/v1/vehicles/1/expenses")
    assert listed.status_code == 200
    assert listed.json()["total"] >= 1

    updated = client.patch(f"/api/v1/expenses/{expense_id}", json={"amount": 15})
    assert updated.status_code == 200
    assert updated.json()["amount"] == 15.0

    deleted = client.delete(f"/api/v1/expenses/{expense_id}")
    assert deleted.status_code == 200
