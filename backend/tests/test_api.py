"""End-to-end REST API tests with FastAPI TestClient."""

from __future__ import annotations

from datetime import date

from app.config import settings


def test_health_and_public_metadata(client) -> None:
    health = client.get("/api/v1/health")
    options = client.get("/api/v1/meta/options")

    assert health.status_code == 200
    assert health.json()["status"] == "ok"
    assert health.json()["vehicles"] == 2
    assert options.status_code == 200
    assert any(item["code"] == "fuel" for item in options.json()["expense_categories"])
    assert options.json()["fuel_types"] == ["АИ92", "АИ95", "АИ95+", "АИ100", "ДТ"]
    assert options.json()["event_categories"]["wash"] == "wash"
    assert options.json()["event_categories"]["oil_filter"] == "filters"
    presets = options.json()["maintenance_presets"]
    codes = {item["code"] for item in presets}
    by_code = {item["code"]: item for item in presets}
    assert {"engine_oil", "atf_at", "mtf_mt", "cvt_fluid", "amt_fluid"} <= codes
    assert {"air_filter", "cabin_filter", "brake_pads_front", "coolant", "brake_fluid"} <= codes
    assert all(item["title"] and item["category"] for item in presets)
    for code in ("engine_oil", "oil_filter", "air_filter"):
        assert by_code[code]["interval_km"] == 5000


def test_maintenance_presets_create_and_update_schedules(client) -> None:
    created = client.post(
        "/api/v1/vehicles/1/schedules",
        json={
            "title": "Масло двигателя (ДВС)",
            "category": "oil",
            "interval_km": 10000,
            "interval_months": 12,
            "note": "[preset:engine_oil]",
        },
    )
    assert created.status_code == 201
    schedule_id = created.json()["id"]

    schedules = client.get("/api/v1/vehicles/1/schedules")
    assert schedules.status_code == 200
    assert [item["id"] for item in schedules.json()] == [schedule_id]

    patched = client.patch(
        f"/api/v1/vehicles/1/schedules/{schedule_id}",
        json={"interval_km": 15000, "is_active": False},
    )
    assert patched.status_code == 200
    assert patched.json()["interval_km"] == 15000.0
    assert patched.json()["is_active"] is False
    assert patched.json()["note"] == "[preset:engine_oil]"

    reminders = client.get("/api/v1/vehicles/1/reminders?include_ok=true")
    assert reminders.status_code == 200
    assert reminders.json() == []

    assert client.delete(f"/api/v1/vehicles/1/schedules/{schedule_id}").status_code == 200


def test_ui_has_edit_controls(client) -> None:
    response = client.get("/ui")

    assert response.status_code == 200
    assert "no-cache" in response.headers["cache-control"]
    body = response.text
    assert "openEdit" in body and "openCreateSchedule" in body
    assert "Регламент" in body
    assert "fuelTypeOptions" in body
    assert "renderIntervals" in body and "saveIntervals" in body
    assert "Интервалы ТО" in body
    assert "setOdometerField" in body
    assert "eventExpenseCategory" in body
    assert "setNoteField" not in body
    assert 'id="noteField"' not in body
    assert 'name="note"' not in body
    assert "vehicleFuelInfo" in body
    assert "Все траты" in body
    assert "Общий пробег" not in body
    assert "По категориям" not in body
    assert "По месяцам" not in body
    assert 'type="hidden" name="category"' in body
    assert 'id="addForm" novalidate' in body
    assert "setAddStatus" in body


def test_vehicle_crud_and_statistics(client) -> None:
    vehicles = client.get("/api/v1/vehicles")
    assert vehicles.status_code == 200
    assert vehicles.json()["total"] == 2
    by_model = {item["model"]: item for item in vehicles.json()["items"]}
    assert by_model["Car 1"]["tank_capacity"] == 50.0
    assert by_model["Car 1"]["fuel_type"] == "АИ95"
    assert by_model["Car 2"]["tank_capacity"] == 45.0
    assert by_model["Car 2"]["fuel_type"] == "АИ92"

    patched = client.patch("/api/v1/vehicles/1", json={"tank_capacity": 50, "fuel_type": "АИ95"})
    assert patched.status_code == 200
    assert patched.json()["tank_capacity"] == 50.0
    assert patched.json()["fuel_type"] == "АИ95"

    first = client.get("/api/v1/vehicles/1")
    assert first.status_code == 200
    assert first.json()["name"] == "Demo Car 1 (2020)"
    assert first.json()["tank_capacity"] == 50.0
    assert first.json()["fuel_type"] == "АИ95"
    assert first.json()["stats"]["mileage"]["readings_count"] == 0

    family = client.get("/api/v1/family/statistics")
    assert family.status_code == 200
    family_by_model = {item["name"]: item for item in family.json()["vehicles"]}
    assert family_by_model["Demo Car 1 (2020)"]["tank_capacity"] == 50.0
    assert family_by_model["Demo Car 1 (2020)"]["fuel_type"] == "АИ95"
    stats_payload = client.get("/api/v1/vehicles/1/statistics").json()
    assert stats_payload["vehicle"]["tank_capacity"] == 50.0
    assert stats_payload["vehicle"]["fuel_type"] == "АИ95"

    mileage = client.post(
        "/api/v1/vehicles/1/mileage",
        json={"odometer": 1000, "event_date": "2024-01-01"},
    )
    assert mileage.status_code == 201
    assert mileage.json()["record"]["odometer"] == 1000.0

    for odometer, event_date in ((1000, "2024-01-10"), (1500, "2024-02-01")):
        fuel = client.post(
            "/api/v1/vehicles/1/fuel",
            json={
                "odometer": odometer,
                "liters": 40,
                "price_per_liter": 2,
                "event_date": event_date,
            },
        )
        assert fuel.status_code == 201
        assert fuel.json()["total_cost"] == 80.0

    stats = client.get("/api/v1/vehicles/1/statistics")
    payload = stats.json()
    assert stats.status_code == 200
    assert payload["fuel"]["average_consumption"] == 8.0
    assert payload["expenses"]["total"] == 160.0
    assert payload["maintenance"]["oil_status"]["status"] == "no_data"


def test_settings_round_trip(client) -> None:
    response = client.patch("/api/v1/settings", json={"currency": "rub", "language": "en"})

    assert response.status_code == 200
    assert response.json()["currency"] == "RUB"
    assert response.json()["language"] == "en"

    again = client.get("/api/v1/settings")
    assert again.json()["currency"] == "RUB"


def test_excel_download_requires_key_or_signed_token(client, monkeypatch) -> None:
    monkeypatch.setattr(settings, "api_key", "secret-key")
    headers = {"X-API-Key": "secret-key"}

    unauthorized = client.get("/api/v1/vehicles")
    assert unauthorized.status_code == 401

    exported = client.post(
        "/api/v1/reports/excel", json={"vehicle_id": 1, "period": "all"}, headers=headers
    )
    assert exported.status_code == 200
    download_url = exported.json()["download_url"]
    assert "token=" in download_url

    # A signed link works in a browser without the API key.
    signed = client.get(download_url)
    assert signed.status_code == 200

    filename = exported.json()["filename"]
    unsigned = client.get(f"/api/v1/reports/download/{filename}")
    assert unsigned.status_code == 403

    wrong_token = client.get(f"/api/v1/reports/download/{filename}", params={"token": "nope"})
    assert wrong_token.status_code == 403

    with_header = client.get(f"/api/v1/reports/download/{filename}", headers=headers)
    assert with_header.status_code == 200


def test_document_upload_download_and_delete(client) -> None:
    upload = client.post(
        "/api/v1/documents/upload",
        files={"file": ("../../invoice.pdf", b"%PDF-1.4 test", "application/pdf")},
        data={"vehicle_id": "1", "event_type": "fuel"},
    )

    assert upload.status_code == 201
    payload = upload.json()
    assert payload["original_name"] == "invoice.pdf"
    assert payload["sha256"]
    assert client.get(payload["download_url"]).status_code == 200

    removed = client.delete(f"/api/v1/documents/{payload['id']}")
    assert removed.status_code == 200
    assert client.get(payload["download_url"]).status_code == 404


def test_backup_api_create_verify_and_download(client) -> None:
    created = client.post("/api/v1/backup")
    assert created.status_code == 201
    backup = created.json()
    assert backup["filename"].startswith("auto_manager_backup_")

    verified = client.post(f"/api/v1/backup/verify/{backup['filename']}")
    assert verified.status_code == 200
    assert verified.json()["valid"] is True

    download = client.get(backup["download_url"])
    assert download.status_code == 200
    assert download.headers["content-type"] == "application/zip"

    listed = client.get("/api/v1/backup")
    assert any(item["filename"] == backup["filename"] for item in listed.json())


def test_family_endpoints(client) -> None:
    client.post(
        "/api/v1/vehicles/1/expenses",
        json={
            "category": "parking",
            "amount": 12.5,
            "event_date": date(2024, 5, 1).isoformat(),
        },
    )

    family = client.get("/api/v1/family/statistics")
    overview = client.get("/api/v1/family/overview")
    comparison = client.get("/api/v1/family/comparison")
    audit = client.get("/api/v1/audit")

    assert family.status_code == 200
    assert family.json()["totals"]["vehicles_count"] == 2
    assert family.json()["totals"]["total_expenses"] == 12.5
    assert overview.json()["total_expenses"] == 12.5
    assert len(comparison.json()) == 2
    assert audit.status_code == 200
    assert audit.json()["total"] >= 1


def test_wash_and_other_expenses_are_counted(client) -> None:
    from datetime import date

    for category, amount in (("wash", 15.0), ("parking", 5.0), ("other", 10.0)):
        created = client.post(
            "/api/v1/vehicles/1/expenses",
            json={
                "category": category,
                "amount": amount,
                "event_date": date(2024, 6, 1).isoformat(),
                "description": f"Тест: {category}",
            },
        )
        assert created.status_code == 201, created.text
        assert created.json()["category"] == category

    stats = client.get("/api/v1/vehicles/1/statistics")
    assert stats.status_code == 200
    expenses = stats.json()["expenses"]
    assert expenses["total"] == 30.0
    assert expenses["by_category"]["wash"] == 15.0
    assert expenses["by_category"]["parking"] == 5.0
    assert expenses["by_category"]["other"] == 10.0

    family = client.get("/api/v1/family/statistics")
    assert family.status_code == 200
    assert family.json()["totals"]["total_expenses"] == 30.0


def test_all_spending_ledger_lists_events_and_simple_expenses_once(client) -> None:
    fuel = client.post(
        "/api/v1/vehicles/1/fuel",
        json={
            "odometer": 1000,
            "liters": 20,
            "price_per_liter": 2,
            "event_date": "2024-06-01",
        },
    )
    assert fuel.status_code == 201
    wash = client.post(
        "/api/v1/vehicles/1/expenses",
        json={
            "category": "wash",
            "amount": 350,
            "event_date": "2024-06-02",
            "description": None,
        },
    )
    assert wash.status_code == 201

    response = client.get("/api/v1/vehicles/1/expenses?limit=5000")
    assert response.status_code == 200
    items = response.json()["items"]
    assert len(items) == 2
    by_source = {item["source_type"]: item for item in items}
    assert by_source["fuel"]["amount"] == 40.0
    assert by_source["fuel"]["odometer"] == 1000.0
    assert by_source["manual"]["category"] == "wash"
    assert by_source["manual"]["amount"] == 350.0
    assert by_source["manual"]["odometer"] is None


def test_invalid_money_payload_is_rejected(client) -> None:
    response = client.post(
        "/api/v1/vehicles/1/expenses",
        json={"category": "fuel", "amount": "not-a-number"},
    )

    assert response.status_code == 422
