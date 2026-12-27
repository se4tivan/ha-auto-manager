"""Excel export engine (openpyxl).

Generates styled .xlsx workbooks on the server.  The API returns a tokenized
download URL; files are never exposed as a public directory listing.
"""

from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime, timedelta
from pathlib import Path
from typing import Any

from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter
from openpyxl.worksheet.worksheet import Worksheet
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.schemas.reports import ExportRequest
from app.config import settings
from app.core.app_settings import base_currency
from app.core.constants import (
    EXPENSE_CATEGORY_LABELS,
)
from app.core.security import signed_download_url
from app.fuel.calculator import full_tank_intervals
from app.reports.statistics import family_statistics, vehicle_statistics
from app.storage.models import (
    ExpenseRecord,
    FuelRecord,
    MaintenanceRecord,
    MileageRecord,
    OilChange,
    RepairRecord,
    ServiceItem,
    Vehicle,
)
from app.utils.date_utils import resolve_period
from app.vehicles.service import get_vehicle, list_vehicles

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(color="FFFFFF", bold=True, size=11)
TITLE_FONT = Font(bold=True, size=14, color="1F3864")
SUBTLE_FILL = PatternFill("solid", fgColor="D9E2F3")
TOTAL_FONT = Font(bold=True)
THIN = Side(style="thin", color="B4C6E7")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)
DATE_FORMAT = "DD.MM.YYYY"
DATETIME_FORMAT = "DD.MM.YYYY HH:MM"
MONEY_FORMAT = "#,##0.00"
NUMBER_FORMAT = "#,##0.0"
PRICE_FORMAT = "#,##0.0000"

SHEETS_VEHICLE = [
    "Vehicle Info",
    "Mileage",
    "Fuel",
    "Oil Changes",
    "Maintenance",
    "Repairs",
    "Expenses",
    "Reminders",
    "Statistics",
]
SHEETS_FAMILY = [
    "Overview",
    "Comparison",
    "Expenses",
    "Fuel",
    "Maintenance",
    "Repairs",
    "Mileage",
    "Statistics",
]


def safe_filename(value: str) -> str:
    value = re.sub(r"[^\w\-. ]+", "_", value, flags=re.UNICODE).strip(" ._")
    value = re.sub(r"\s+", "_", value)
    return value or "export"


def _filter_dates(rows: list[Any], start: date | None, end: date | None) -> list[Any]:
    return [
        row
        for row in rows
        if (start is None or row.event_date >= start) and (end is None or row.event_date <= end)
    ]


def _write_title(ws: Worksheet, title: str, subtitle: str = "") -> int:
    ws["A1"] = title
    ws["A1"].font = TITLE_FONT
    ws.merge_cells(start_row=1, start_column=1, end_row=1, end_column=8)
    if subtitle:
        ws["A2"] = subtitle
        ws["A2"].font = Font(italic=True, color="666666")
        ws.merge_cells(start_row=2, start_column=1, end_row=2, end_column=8)
        return 3
    return 2


def _write_table(
    ws: Worksheet,
    headers: list[str],
    rows: list[list[Any]],
    *,
    start_row: int = 1,
    widths: list[int] | None = None,
    money_columns: set[int] | None = None,
    number_columns: set[int] | None = None,
    price_columns: set[int] | None = None,
    date_columns: set[int] | None = None,
    total_columns: set[int] | None = None,
    total_label: str = "Итого",
) -> int:
    money_columns = money_columns or set()
    number_columns = number_columns or set()
    price_columns = price_columns or set()
    date_columns = date_columns or set()
    total_columns = total_columns or set()

    for column, header in enumerate(headers, start=1):
        cell = ws.cell(row=start_row, column=column, value=header)
        cell.fill = HEADER_FILL
        cell.font = HEADER_FONT
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        cell.border = BORDER
    ws.row_dimensions[start_row].height = 30

    for row_index, values in enumerate(rows, start=start_row + 1):
        for column, value in enumerate(values, start=1):
            cell = ws.cell(row=row_index, column=column, value=value)
            cell.border = BORDER
            if column in date_columns and isinstance(value, (date, datetime)):
                cell.number_format = DATETIME_FORMAT if isinstance(value, datetime) else DATE_FORMAT
            elif column in money_columns:
                cell.number_format = MONEY_FORMAT
            elif column in price_columns:
                cell.number_format = PRICE_FORMAT
            elif column in number_columns:
                cell.number_format = NUMBER_FORMAT

    if widths:
        for index, width in enumerate(widths, start=1):
            ws.column_dimensions[get_column_letter(index)].width = width
    if rows:
        ws.auto_filter.ref = (
            f"A{start_row}:{get_column_letter(len(headers))}{start_row + len(rows)}"
        )
    ws.freeze_panes = ws.cell(row=start_row + 1, column=1)
    if total_columns and rows:
        total_row = start_row + len(rows) + 1
        ws.cell(row=total_row, column=1, value=total_label).font = TOTAL_FONT
        for column in total_columns:
            letter = get_column_letter(column)
            cell = ws.cell(
                row=total_row,
                column=column,
                value=f"=SUM({letter}{start_row + 1}:{letter}{start_row + len(rows)})",
            )
            cell.font = TOTAL_FONT
            cell.number_format = MONEY_FORMAT
            cell.fill = SUBTLE_FILL
        for column in range(1, len(headers) + 1):
            ws.cell(row=total_row, column=column).border = BORDER
    return start_row + len(rows)


def _print_setup(ws: Worksheet) -> None:
    ws.page_setup.orientation = "landscape"
    ws.page_setup.fitToWidth = 1
    ws.sheet_properties.pageSetUpPr.fitToPage = True
    ws.print_title_rows = "1:1"


def _sheet_items(session: Session, parent_type: str, parent_id: int) -> str:
    items = session.scalars(
        select(ServiceItem).where(
            ServiceItem.parent_type == parent_type, ServiceItem.parent_id == parent_id
        )
    ).all()
    return "; ".join(f"{item.name} × {item.quantity} = {item.amount:.2f}" for item in items)


def _mileage_rows(session: Session, vehicle_id: int, start: date | None, end: date | None):
    rows = _filter_dates(
        list(
            session.scalars(
                select(MileageRecord)
                .where(MileageRecord.vehicle_id == vehicle_id)
                .order_by(MileageRecord.event_date, MileageRecord.id)
            ).all()
        ),
        start,
        end,
    )
    return [[row.event_date, float(row.odometer), row.source, row.note] for row in rows]


def _fuel_rows(session: Session, vehicle_id: int, start: date | None, end: date | None):
    records = list(
        session.scalars(
            select(FuelRecord)
            .where(FuelRecord.vehicle_id == vehicle_id)
            .order_by(FuelRecord.event_date, FuelRecord.id)
        ).all()
    )
    intervals = {item.to_record_id: item for item in full_tank_intervals(records)}
    filtered = _filter_dates(records, start, end)
    return [
        [
            row.event_date,
            row.event_time,
            float(row.odometer),
            float(row.liters),
            float(row.price_per_liter),
            float(row.total_cost),
            row.currency,
            "Да" if row.is_full_tank else "Нет",
            row.station_name,
            row.fuel_type,
            float(intervals[row.id].consumption) if row.id in intervals else None,
            row.note,
        ]
        for row in filtered
    ]


def _oil_rows(session: Session, vehicle_id: int, start: date | None, end: date | None):
    rows = _filter_dates(
        list(
            session.scalars(
                select(OilChange)
                .where(OilChange.vehicle_id == vehicle_id)
                .order_by(OilChange.event_date, OilChange.id)
            ).all()
        ),
        start,
        end,
    )
    return [
        [
            row.event_date,
            float(row.odometer),
            row.brand,
            row.oil_name,
            row.viscosity,
            float(row.volume_l) if row.volume_l is not None else None,
            float(row.oil_cost),
            float(row.filter_cost),
            float(row.labor_cost),
            float(row.total_cost),
            row.currency,
            row.service_name,
            float(row.interval_km) if row.interval_km is not None else None,
            float(row.next_odometer) if row.next_odometer is not None else None,
            row.next_date,
            row.note,
        ]
        for row in rows
    ]


def _maintenance_rows(
    session: Session, model, vehicle_id: int, start: date | None, end: date | None
) -> list[list[Any]]:
    rows = _filter_dates(
        list(
            session.scalars(
                select(model)
                .where(model.vehicle_id == vehicle_id)
                .order_by(model.event_date, model.id)
            ).all()
        ),
        start,
        end,
    )
    result = []
    for row in rows:
        parent = "maintenance" if model is MaintenanceRecord else "repair"
        result.append(
            [
                row.event_date,
                float(row.odometer),
                row.category,
                row.title,
                getattr(row, "description", None),
                float(row.parts_cost),
                float(row.labor_cost),
                float(row.total_cost),
                row.currency,
                row.service_name,
                _sheet_items(session, parent, row.id),
                row.note,
            ]
        )
    return result


def _expense_rows(session: Session, vehicle_id: int | None, start: date | None, end: date | None):
    stmt = select(ExpenseRecord)
    if vehicle_id is not None:
        stmt = stmt.where(ExpenseRecord.vehicle_id == vehicle_id)
    rows = _filter_dates(
        list(session.scalars(stmt.order_by(ExpenseRecord.event_date)).all()), start, end
    )
    vehicles = {vehicle.id: vehicle.name for vehicle in session.scalars(select(Vehicle)).all()}
    return [
        [
            row.event_date,
            vehicles.get(row.vehicle_id, row.vehicle_id),
            float(row.odometer) if row.odometer is not None else None,
            EXPENSE_CATEGORY_LABELS.get(row.category, row.category),
            float(row.amount),
            row.currency,
            row.description,
            row.source_type,
            row.note,
        ]
        for row in rows
    ]


def _reminder_rows(session: Session, vehicle_id: int, statistics: dict) -> list[list[Any]]:
    return [
        [
            item["title"],
            item["status"],
            item.get("due_date"),
            item.get("due_odometer"),
            item.get("remaining_km"),
            item.get("remaining_days"),
            item.get("message"),
        ]
        for item in statistics["reminders"]
    ]


def _add_fuel_chart(ws: Worksheet, data_end_row: int) -> None:
    if data_end_row < 2:
        return
    chart = LineChart()
    chart.title = "Расход топлива, л/100 км"
    chart.y_axis.title = "л/100 км"
    chart.x_axis.title = "Дата"
    data = Reference(ws, min_col=11, min_row=1, max_row=data_end_row)
    dates = Reference(ws, min_col=1, min_row=2, max_row=data_end_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(dates)
    chart.height = 8
    chart.width = 18
    ws.add_chart(chart, "N2")


def _add_mileage_chart(ws: Worksheet, data_end_row: int) -> None:
    if data_end_row < 2:
        return
    chart = LineChart()
    chart.title = "Изменение пробега"
    chart.y_axis.title = "км"
    chart.x_axis.title = "Дата"
    data = Reference(ws, min_col=2, min_row=1, max_row=data_end_row)
    dates = Reference(ws, min_col=1, min_row=2, max_row=data_end_row)
    chart.add_data(data, titles_from_data=True)
    chart.set_categories(dates)
    chart.height = 8
    chart.width = 18
    ws.add_chart(chart, "F2")


def _vehicle_info_sheet(ws: Worksheet, vehicle: Vehicle) -> None:
    info = [
        ("Название", vehicle.name),
        ("Марка", vehicle.make),
        ("Модель", vehicle.model),
        ("Год выпуска", vehicle.year),
        ("VIN", vehicle.vin),
        ("Регистрационный номер", vehicle.registration_number),
        ("Объём двигателя", float(vehicle.engine_volume) if vehicle.engine_volume else None),
        ("Тип двигателя", vehicle.engine_type),
        ("Коробка передач", vehicle.transmission_type),
        ("Объём бака, л", float(vehicle.tank_capacity) if vehicle.tank_capacity else None),
        ("Топливо", vehicle.fuel_type),
        ("Начальный пробег, км", float(vehicle.initial_odometer)),
        ("Текущий пробег, км", float(vehicle.current_odometer)),
        ("Валюта", vehicle.currency),
        ("Единица пробега", vehicle.distance_unit),
        ("Единица топлива", vehicle.fuel_unit),
        ("Примечание", vehicle.notes),
        ("Экспортировано", datetime.now(UTC).strftime("%d.%m.%Y %H:%M UTC")),
    ]
    _write_title(ws, f"Автомобиль: {vehicle.name}", "Информация об автомобиле")
    for index, (key, value) in enumerate(info, start=4):
        ws.cell(row=index, column=1, value=key).font = Font(bold=True)
        ws.cell(row=index, column=2, value=value)
        ws.cell(row=index, column=1).fill = SUBTLE_FILL
        ws.cell(row=index, column=2).border = BORDER
    ws.column_dimensions["A"].width = 28
    ws.column_dimensions["B"].width = 42
    _print_setup(ws)


def _stats_sheet(ws: Worksheet, stats: dict) -> None:
    _write_title(
        ws,
        "Статистика",
        f"Период: {stats['mileage']['period']} · создано {datetime.now(UTC):%d.%m.%Y %H:%M}",
    )
    row = 4
    sections = [
        (
            "Пробег",
            [
                ("Текущий пробег, км", stats["vehicle"]["current_odometer"]),
                ("Пробег за период, км", stats["mileage"]["period_distance"]),
                ("Средний пробег в день, км", stats["mileage"]["average_daily"]),
            ],
        ),
        (
            "Топливо",
            [
                ("Заправок", stats["fuel"]["refuelings_count"]),
                ("Объём, л", stats["fuel"]["total_liters"]),
                ("Стоимость", stats["fuel"]["total_cost"]),
                ("Средняя цена за литр", stats["fuel"]["average_price_per_liter"]),
                ("Средний расход, л/100 км", stats["fuel"]["average_consumption"]),
                ("Последний расход, л/100 км", stats["fuel"]["last_consumption"]),
                ("Минимальный расход", stats["fuel"]["min_consumption"]),
                ("Максимальный расход", stats["fuel"]["max_consumption"]),
                ("Стоимость 100 км", stats["fuel"]["cost_per_100km"]),
                ("Стоимость 1 км", stats["fuel"]["cost_per_km"]),
            ],
        ),
        (
            "Расходы",
            [
                ("Всего за период", stats["expenses"]["total"]),
                ("Валюта", stats["expenses"]["currency"]),
                ("Стоимость 1 км", stats["expenses"]["cost_per_km"]),
            ],
        ),
    ]
    for title, values in sections:
        ws.cell(row=row, column=1, value=title).font = Font(bold=True, color="1F3864", size=12)
        row += 1
        for key, value in values:
            ws.cell(row=row, column=1, value=key)
            cell = ws.cell(row=row, column=2, value=value)
            cell.border = BORDER
            if isinstance(value, (int, float)):
                cell.number_format = MONEY_FORMAT
            row += 1
        row += 1

    ws.cell(row=row, column=1, value="Расходы по категориям").font = Font(bold=True, size=12)
    row += 1
    ws.cell(row=row, column=1, value="Категория").font = TOTAL_FONT
    ws.cell(row=row, column=2, value="Сумма").font = TOTAL_FONT
    row += 1
    category_start = row
    for category, amount in stats["expenses"]["by_category"].items():
        ws.cell(row=row, column=1, value=EXPENSE_CATEGORY_LABELS.get(category, category))
        cell = ws.cell(row=row, column=2, value=amount)
        cell.number_format = MONEY_FORMAT
        row += 1
    if row > category_start:
        chart = BarChart()
        chart.title = "Расходы по категориям"
        data = Reference(ws, min_col=2, min_row=category_start - 1, max_row=row - 1)
        cats = Reference(ws, min_col=1, min_row=category_start, max_row=row - 1)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.height = 8
        chart.width = 16
        ws.add_chart(chart, f"D{category_start}")
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 20
    _print_setup(ws)


def _vehicle_workbook(
    session: Session, vehicle: Vehicle, period: str, start, end
) -> tuple[Workbook, list[str]]:
    wb = Workbook()
    wb.remove(wb.active)
    stats = vehicle_statistics(session, vehicle.id, period=period, from_date=start, to_date=end)

    ws = wb.create_sheet("Vehicle Info")
    _vehicle_info_sheet(ws, vehicle)

    ws = wb.create_sheet("Mileage")
    end_row = _write_table(
        ws,
        ["Дата", "Пробег, км", "Источник", "Примечание"],
        _mileage_rows(session, vehicle.id, start, end),
        widths=[14, 14, 18, 50],
        number_columns={2},
        date_columns={1},
    )
    _add_mileage_chart(ws, end_row)
    _print_setup(ws)

    ws = wb.create_sheet("Fuel")
    end_row = _write_table(
        ws,
        [
            "Дата",
            "Время",
            "Пробег, км",
            "Литры",
            "Цена за литр",
            "Стоимость",
            "Валюта",
            "Полный бак",
            "АЗС",
            "Топливо",
            "Расход, л/100 км",
            "Примечание",
        ],
        _fuel_rows(session, vehicle.id, start, end),
        widths=[12, 8, 12, 10, 13, 12, 8, 12, 18, 12, 16, 40],
        money_columns={6},
        price_columns={5},
        number_columns={3, 4, 11},
        date_columns={1},
        total_columns={4, 6},
    )
    _add_fuel_chart(ws, end_row)
    _print_setup(ws)

    ws = wb.create_sheet("Oil Changes")
    _write_table(
        ws,
        [
            "Дата",
            "Пробег, км",
            "Марка",
            "Масло",
            "Вязкость",
            "Объём, л",
            "Масло, сумма",
            "Фильтр, сумма",
            "Работа, сумма",
            "Итого",
            "Валюта",
            "Сервис",
            "Интервал, км",
            "След. пробег",
            "След. дата",
            "Примечание",
        ],
        _oil_rows(session, vehicle.id, start, end),
        widths=[12, 12, 14, 20, 10, 10, 12, 12, 12, 12, 8, 20, 12, 13, 12, 40],
        money_columns={7, 8, 9, 10},
        number_columns={2, 6, 13, 14},
        date_columns={1, 15},
        total_columns={7, 8, 9, 10},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Maintenance")
    _write_table(
        ws,
        [
            "Дата",
            "Пробег, км",
            "Категория",
            "Работа",
            "Описание",
            "Запчасти",
            "Работа, сумма",
            "Итого",
            "Валюта",
            "Сервис",
            "Позиции",
            "Примечание",
        ],
        _maintenance_rows(session, MaintenanceRecord, vehicle.id, start, end),
        widths=[12, 12, 16, 30, 28, 12, 13, 12, 8, 20, 45, 40],
        money_columns={6, 7, 8},
        number_columns={2},
        date_columns={1},
        total_columns={6, 7, 8},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Repairs")
    _write_table(
        ws,
        [
            "Дата",
            "Пробег, км",
            "Категория",
            "Работа",
            "Описание",
            "Запчасти",
            "Работа, сумма",
            "Итого",
            "Валюта",
            "Сервис",
            "Позиции",
            "Примечание",
        ],
        _maintenance_rows(session, RepairRecord, vehicle.id, start, end),
        widths=[12, 12, 16, 30, 28, 12, 13, 12, 8, 20, 45, 40],
        money_columns={6, 7, 8},
        number_columns={2},
        date_columns={1},
        total_columns={6, 7, 8},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Expenses")
    _write_table(
        ws,
        [
            "Дата",
            "Пробег, км",
            "Категория",
            "Сумма",
            "Валюта",
            "Описание",
            "Источник",
            "Примечание",
        ],
        _expense_rows(session, vehicle.id, start, end),
        widths=[12, 12, 22, 14, 8, 30, 12, 40],
        money_columns={4},
        number_columns={2},
        date_columns={1},
        total_columns={4},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Reminders")
    _write_table(
        ws,
        [
            "Обслуживание",
            "Статус",
            "Целевая дата",
            "Целевой пробег",
            "Осталось км",
            "Осталось дней",
            "Сообщение",
        ],
        _reminder_rows(session, vehicle.id, stats),
        widths=[32, 14, 14, 16, 14, 14, 60],
        number_columns={4, 5, 6},
        date_columns={3},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Statistics")
    _stats_sheet(ws, stats)
    return wb, SHEETS_VEHICLE


def _family_overview(ws: Worksheet, stats: dict) -> None:
    _write_title(
        ws,
        "Семейный автомобильный отчёт",
        f"Создано {datetime.now(UTC):%d.%m.%Y %H:%M} · период: {stats['vehicles'][0]['fuel']['period'] if stats['vehicles'] else 'all'}",
    )
    headers = [
        "Автомобиль",
        "Текущий пробег",
        "Пробег за период",
        "Заправок",
        "Объём, л",
        "Стоимость топлива",
        "Расход, л/100 км",
        "Обслуживание",
        "Ремонт",
        "Всего расходов",
    ]
    rows = []
    for row in stats["vehicles"]:
        rows.append(
            [
                row["name"],
                row["current_odometer"],
                row["mileage"]["period_distance"],
                row["fuel"]["refuelings_count"],
                row["fuel"]["total_liters"],
                row["fuel"]["total_cost"],
                row["fuel"]["average_consumption"],
                row["expenses"]["by_category"].get("maintenance", 0)
                + row["expenses"]["by_category"].get("oil", 0),
                row["expenses"]["by_category"].get("repair", 0)
                + row["expenses"]["by_category"].get("parts", 0),
                row["expenses"]["total"],
            ]
        )
    totals_row = 4 + len(rows) + 2
    _write_table(
        ws,
        headers,
        rows,
        start_row=4,
        widths=[26, 14, 15, 10, 10, 14, 14, 14, 12, 14],
        number_columns={2, 3, 4, 5, 7, 8, 9},
        money_columns={6, 10},
    )
    ws.cell(row=totals_row, column=1, value="Итого").font = TOTAL_FONT
    for column in (2, 3, 4, 5, 6, 8, 9, 10):
        letter = get_column_letter(column)
        cell = ws.cell(
            row=totals_row,
            column=column,
            value=f"=SUM({letter}5:{letter}{4 + len(rows)})",
        )
        cell.font = TOTAL_FONT
        cell.number_format = MONEY_FORMAT
        cell.fill = SUBTLE_FILL
    ws.cell(row=totals_row + 2, column=1, value="Валюта").font = TOTAL_FONT
    ws.cell(row=totals_row + 2, column=2, value=stats["totals"]["currency"])
    _print_setup(ws)


def _family_workbook(session: Session, period: str, start, end) -> tuple[Workbook, list[str]]:
    wb = Workbook()
    wb.remove(wb.active)
    stats = family_statistics(session, period=period, from_date=start, to_date=end)
    vehicles, _ = list_vehicles(session)
    currency = base_currency(session)

    ws = wb.create_sheet("Overview")
    _family_overview(ws, stats)

    ws = wb.create_sheet("Comparison")
    comparison = stats["comparison"]
    headers = [
        "Показатель",
        *[row["name"] for row in comparison],
    ]
    keys = [
        ("Текущий пробег, км", "current_odometer"),
        ("Пробег за период, км", "period_distance"),
        ("Количество заправок", "refuelings_count"),
        ("Объём топлива, л", "total_liters"),
        ("Стоимость топлива", "fuel_cost"),
        ("Средний расход, л/100 км", "average_consumption"),
        ("Средняя цена за литр", "average_price_per_liter"),
        ("Стоимость 100 км", "cost_per_100km"),
        ("Стоимость обслуживания", "maintenance_cost"),
        ("Стоимость ремонта", "repair_cost"),
        ("Общие расходы", "total_expenses"),
        ("Средние расходы в месяц", "average_monthly_expenses"),
        ("Стоимость 1 км", "cost_per_km"),
        ("Статус замены масла", "oil_status"),
        ("Достоверность расхода", "fuel_data_reliable"),
    ]
    rows = []
    for label, key in keys:
        rows.append(
            [
                label,
                *[row.get(key) if row.get(key) is not None else "Нет данных" for row in comparison],
            ]
        )
    _write_table(
        ws,
        headers,
        rows,
        widths=[34, *[24 for _ in comparison]],
        money_columns=set(range(2, 2 + len(comparison))),
    )
    ws.cell(row=2 + len(rows) + 2, column=1, value="Валюта").font = TOTAL_FONT
    ws.cell(row=2 + len(rows) + 2, column=2, value=currency)
    _print_setup(ws)

    ws = wb.create_sheet("Expenses")
    _write_table(
        ws,
        [
            "Дата",
            "Автомобиль",
            "Пробег, км",
            "Категория",
            "Сумма",
            "Валюта",
            "Описание",
            "Источник",
            "Примечание",
        ],
        _expense_rows(session, None, start, end),
        widths=[12, 26, 12, 22, 14, 8, 30, 12, 40],
        money_columns={5},
        number_columns={3},
        date_columns={1},
        total_columns={5},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Fuel")
    fuel_rows = []
    for vehicle in vehicles:
        for row in _fuel_rows(session, vehicle.id, start, end):
            fuel_rows.append([vehicle.name, *row])
    _write_table(
        ws,
        [
            "Автомобиль",
            "Дата",
            "Время",
            "Пробег, км",
            "Литры",
            "Цена за литр",
            "Стоимость",
            "Валюта",
            "Полный бак",
            "АЗС",
            "Топливо",
            "Расход, л/100 км",
            "Примечание",
        ],
        fuel_rows,
        widths=[26, 12, 8, 12, 10, 13, 12, 8, 12, 18, 12, 16, 40],
        money_columns={7},
        price_columns={6},
        number_columns={3, 4, 5, 12},
        date_columns={2},
        total_columns={5, 7},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Maintenance")
    rows = []
    for vehicle in vehicles:
        for row in _maintenance_rows(session, MaintenanceRecord, vehicle.id, start, end):
            rows.append([vehicle.name, *row])
    _write_table(
        ws,
        [
            "Автомобиль",
            "Дата",
            "Пробег, км",
            "Категория",
            "Работа",
            "Описание",
            "Запчасти",
            "Работа, сумма",
            "Итого",
            "Валюта",
            "Сервис",
            "Позиции",
            "Примечание",
        ],
        rows,
        widths=[26, 12, 12, 16, 30, 28, 12, 13, 12, 8, 20, 45, 40],
        money_columns={7, 8, 9},
        number_columns={3},
        date_columns={2},
        total_columns={7, 8, 9},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Repairs")
    rows = []
    for vehicle in vehicles:
        for row in _maintenance_rows(session, RepairRecord, vehicle.id, start, end):
            rows.append([vehicle.name, *row])
    _write_table(
        ws,
        [
            "Автомобиль",
            "Дата",
            "Пробег, км",
            "Категория",
            "Работа",
            "Описание",
            "Запчасти",
            "Работа, сумма",
            "Итого",
            "Валюта",
            "Сервис",
            "Позиции",
            "Примечание",
        ],
        rows,
        widths=[26, 12, 12, 16, 30, 28, 12, 13, 12, 8, 20, 45, 40],
        money_columns={7, 8, 9},
        number_columns={3},
        date_columns={2},
        total_columns={7, 8, 9},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Mileage")
    rows = []
    for vehicle in vehicles:
        for row in _mileage_rows(session, vehicle.id, start, end):
            rows.append([vehicle.name, *row])
    _write_table(
        ws,
        ["Автомобиль", "Дата", "Пробег, км", "Источник", "Примечание"],
        rows,
        widths=[26, 14, 14, 18, 50],
        number_columns={3},
        date_columns={2},
    )
    _print_setup(ws)

    ws = wb.create_sheet("Statistics")
    row = _write_title(ws, "Общая статистика", "Семейный отчёт")
    ws.cell(row=row, column=1, value="Показатель").font = TOTAL_FONT
    ws.cell(row=row, column=2, value="Значение").font = TOTAL_FONT
    row += 1
    values = [
        ("Автомобилей", stats["totals"]["vehicles_count"]),
        ("Общий пробег, км", stats["totals"]["total_mileage"]),
        ("Пробег за период, км", stats["totals"]["period_distance"]),
        ("Общие расходы", stats["totals"]["total_expenses"]),
        ("Топливо", stats["totals"]["fuel_cost"]),
        ("Обслуживание", stats["totals"]["maintenance_cost"]),
        ("Ремонт", stats["totals"]["repair_cost"]),
        ("Валюта", stats["totals"]["currency"]),
    ]
    for key, value in values:
        ws.cell(row=row, column=1, value=key)
        cell = ws.cell(row=row, column=2, value=value)
        if isinstance(value, (int, float)):
            cell.number_format = MONEY_FORMAT
        row += 1
    row += 1
    ws.cell(row=row, column=1, value="Расходы по категориям").font = Font(bold=True, size=12)
    row += 1
    category_start = row
    for category, amount in stats["expenses"]["by_category"].items():
        ws.cell(row=row, column=1, value=EXPENSE_CATEGORY_LABELS.get(category, category))
        cell = ws.cell(row=row, column=2, value=amount)
        cell.number_format = MONEY_FORMAT
        row += 1
    if row > category_start:
        chart = BarChart()
        chart.title = "Семейные расходы по категориям"
        data = Reference(ws, min_col=2, min_row=category_start - 1, max_row=row - 1)
        cats = Reference(ws, min_col=1, min_row=category_start, max_row=row - 1)
        chart.add_data(data, titles_from_data=True)
        chart.set_categories(cats)
        chart.height = 9
        chart.width = 18
        ws.add_chart(chart, f"D{category_start}")
    ws.column_dimensions["A"].width = 38
    ws.column_dimensions["B"].width = 20
    _print_setup(ws)
    return wb, SHEETS_FAMILY


def export_excel(session: Session, payload: ExportRequest) -> dict:
    resolved = resolve_period(payload.period, payload.from_date, payload.to_date)
    if payload.vehicle_id is None:
        wb, sheets = _family_workbook(session, payload.period, resolved.start, resolved.end)
        base = "Family_Auto_Report"
    else:
        vehicle = get_vehicle(session, payload.vehicle_id)
        wb, sheets = _vehicle_workbook(
            session, vehicle, payload.period, resolved.start, resolved.end
        )
        base = safe_filename(vehicle.name)
    settings.export_dir.mkdir(parents=True, exist_ok=True)
    token = uuid.uuid4().hex[:12]
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    filename = f"{base}_{stamp}_{token}.xlsx"
    path = settings.export_dir / filename
    wb.save(path)
    _cleanup_exports()
    return {
        "filename": filename,
        "download_url": signed_download_url("/api/v1/reports/download", filename),
        "expires_at": datetime.now(UTC) + timedelta(hours=settings.export_ttl_hours),
        "size_bytes": path.stat().st_size,
        "sheets": sheets,
    }


def _cleanup_exports() -> None:
    cutoff = datetime.now(UTC).timestamp() - settings.export_ttl_hours * 3600
    for path in settings.export_dir.glob("*.xlsx"):
        try:
            if path.stat().st_mtime < cutoff:
                path.unlink()
        except OSError:
            continue


def resolve_export_path(filename: str) -> Path:
    if not re.fullmatch(r"[A-Za-z0-9_.\-]+\.xlsx", filename):
        from app.core.exceptions import ValidationError

        raise ValidationError("Некорректное имя файла экспорта")
    path = (settings.export_dir / filename).resolve()
    if path.parent != settings.export_dir.resolve() or not path.is_file():
        from app.core.exceptions import NotFoundError

        raise NotFoundError("Файл экспорта не найден или истёк")
    return path


__all__ = ["SHEETS_FAMILY", "SHEETS_VEHICLE", "export_excel", "resolve_export_path"]
