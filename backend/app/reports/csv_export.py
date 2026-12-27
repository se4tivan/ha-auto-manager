"""CSV export for individual tables (UTF-8 with BOM, ``;`` delimiter)."""

from __future__ import annotations

import csv
import io
from datetime import date
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.constants import EXPENSE_CATEGORY_LABELS
from app.storage.models import (
    ExpenseRecord,
    FuelRecord,
    MaintenanceRecord,
    MileageRecord,
    OilChange,
    RepairRecord,
    Vehicle,
)

ENTITIES = ("mileage", "fuel", "oil", "maintenance", "repairs", "expenses", "vehicles")


def _fmt(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, date):
        return value.strftime("%d.%m.%Y")
    return str(value)


def _collect(
    session: Session,
    entity: str,
    vehicle_id: int | None,
    start: date | None,
    end: date | None,
) -> tuple[list[str], list[list[Any]], str]:
    def filtered(model):
        stmt = select(model)
        if vehicle_id is not None and hasattr(model, "vehicle_id"):
            stmt = stmt.where(model.vehicle_id == vehicle_id)
        if hasattr(model, "event_date"):
            if start:
                stmt = stmt.where(model.event_date >= start)
            if end:
                stmt = stmt.where(model.event_date <= end)
        return list(session.scalars(stmt.order_by(model.id)).all())

    if entity == "vehicles":
        vehicles = filtered(Vehicle)
        return (
            ["ID", "Название", "Марка", "Модель", "Год", "VIN", "Номер", "Пробег", "Валюта"],
            [
                [
                    row.id,
                    row.name,
                    row.make,
                    row.model,
                    row.year,
                    row.vin,
                    row.registration_number,
                    row.current_odometer,
                    row.currency,
                ]
                for row in vehicles
            ],
            "vehicles",
        )
    if entity == "mileage":
        rows = filtered(MileageRecord)
        return (
            ["ID", "Автомобиль", "Дата", "Пробег", "Источник", "Примечание"],
            [[r.id, r.vehicle_id, r.event_date, r.odometer, r.source, r.note] for r in rows],
            "mileage",
        )
    if entity == "fuel":
        rows = filtered(FuelRecord)
        return (
            [
                "ID",
                "Автомобиль",
                "Дата",
                "Пробег",
                "Литры",
                "Цена за литр",
                "Стоимость",
                "Валюта",
                "Полный бак",
                "АЗС",
                "Топливо",
                "Примечание",
            ],
            [
                [
                    r.id,
                    r.vehicle_id,
                    r.event_date,
                    r.odometer,
                    r.liters,
                    r.price_per_liter,
                    r.total_cost,
                    r.currency,
                    "Да" if r.is_full_tank else "Нет",
                    r.station_name,
                    r.fuel_type,
                    r.note,
                ]
                for r in rows
            ],
            "fuel",
        )
    if entity == "oil":
        rows = filtered(OilChange)
        return (
            [
                "ID",
                "Автомобиль",
                "Дата",
                "Пробег",
                "Марка",
                "Масло",
                "Вязкость",
                "Объём",
                "Итого",
                "Валюта",
                "След. пробег",
                "След. дата",
                "Сервис",
                "Примечание",
            ],
            [
                [
                    r.id,
                    r.vehicle_id,
                    r.event_date,
                    r.odometer,
                    r.brand,
                    r.oil_name,
                    r.viscosity,
                    r.volume_l,
                    r.total_cost,
                    r.currency,
                    r.next_odometer,
                    r.next_date,
                    r.service_name,
                    r.note,
                ]
                for r in rows
            ],
            "oil_changes",
        )
    if entity in {"maintenance", "repairs"}:
        model = MaintenanceRecord if entity == "maintenance" else RepairRecord
        rows = filtered(model)
        return (
            [
                "ID",
                "Автомобиль",
                "Дата",
                "Пробег",
                "Категория",
                "Работа",
                "Запчасти",
                "Работа, сумма",
                "Итого",
                "Валюта",
                "Сервис",
                "Примечание",
            ],
            [
                [
                    r.id,
                    r.vehicle_id,
                    r.event_date,
                    r.odometer,
                    r.category,
                    r.title,
                    r.parts_cost,
                    r.labor_cost,
                    r.total_cost,
                    r.currency,
                    r.service_name,
                    r.note,
                ]
                for r in rows
            ],
            entity,
        )
    if entity == "expenses":
        rows = filtered(ExpenseRecord)
        return (
            [
                "ID",
                "Автомобиль",
                "Дата",
                "Пробег",
                "Категория",
                "Сумма",
                "Валюта",
                "Описание",
                "Источник",
                "Примечание",
            ],
            [
                [
                    r.id,
                    r.vehicle_id,
                    r.event_date,
                    r.odometer,
                    EXPENSE_CATEGORY_LABELS.get(r.category, r.category),
                    r.amount,
                    r.currency,
                    r.description,
                    r.source_type,
                    r.note,
                ]
                for r in rows
            ],
            "expenses",
        )
    from app.core.exceptions import ValidationError

    raise ValidationError("Неизвестная таблица для CSV", details={"allowed": list(ENTITIES)})


def export_csv(
    session: Session,
    *,
    entity: str,
    vehicle_id: int | None = None,
    start: date | None = None,
    end: date | None = None,
) -> tuple[bytes, str]:
    headers, rows, name = _collect(session, entity, vehicle_id, start, end)
    buffer = io.StringIO()
    buffer.write("\ufeff")
    writer = csv.writer(buffer, delimiter=";", lineterminator="\r\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow([_fmt(value) for value in row])
    filename = f"{name}_{date.today():%Y%m%d}.csv"
    return buffer.getvalue().encode("utf-8"), filename
