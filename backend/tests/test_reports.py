"""Excel/CSV export and download-link safety."""

from __future__ import annotations

from datetime import date, timedelta
from decimal import Decimal

import pytest
from app.api.schemas.mileage import MileageCreate
from app.api.schemas.reports import ExportRequest
from app.core.exceptions import NotFoundError, ValidationError
from app.mileage.manager import add_record
from app.reports.csv_export import ENTITIES, export_csv
from app.reports.excel_export import export_excel, resolve_export_path
from openpyxl import load_workbook


def _seed(db) -> None:
    add_record(db, 1, MileageCreate(odometer=Decimal("1000"), event_date=date(2024, 1, 1)))
    add_record(db, 1, MileageCreate(odometer=Decimal("2500"), event_date=date(2024, 2, 1)))


def test_vehicle_excel_report_contains_sheets_and_formatting(db) -> None:
    _seed(db)
    result = export_excel(db, ExportRequest(vehicle_id=1, period="all"))
    path = resolve_export_path(result["filename"])

    assert path.is_file()
    assert result["filename"].startswith("Demo_Car_1__2020_")
    assert result["download_url"].startswith("/api/v1/reports/download/")
    assert "Mileage" in result["sheets"]
    assert "Statistics" in result["sheets"]

    workbook = load_workbook(path)
    try:
        assert {"Vehicle Info", "Mileage", "Fuel", "Expenses", "Statistics"} <= set(
            workbook.sheetnames
        )
        mileage = workbook["Mileage"]
        assert mileage.freeze_panes is not None
        assert mileage.auto_filter.ref is not None
        values = [cell.value for row in mileage.iter_rows() for cell in row]
        assert 2500.0 in values or 2500 in values
    finally:
        workbook.close()


def test_family_excel_report(db) -> None:
    _seed(db)
    result = export_excel(db, ExportRequest(period="all"))

    assert result["filename"].startswith("Family_Auto_Report_")
    workbook = load_workbook(resolve_export_path(result["filename"]))
    try:
        assert {"Overview", "Comparison", "Statistics"} <= set(workbook.sheetnames)
    finally:
        workbook.close()


def test_export_path_traversal_and_missing_file(db) -> None:
    with pytest.raises(ValidationError):
        resolve_export_path("../secret.xlsx")
    with pytest.raises(ValidationError):
        resolve_export_path("not-an-xlsx.txt")
    with pytest.raises(NotFoundError):
        resolve_export_path("missing_00000000_000000_000000000000.xlsx")


def test_csv_export_for_every_entity(db) -> None:
    _seed(db)

    for entity in ENTITIES:
        data, filename = export_csv(db, entity=entity, vehicle_id=1)
        assert data.startswith(b"\xef\xbb\xbf")
        assert filename.endswith(".csv")
        assert ";" in data.decode("utf-8-sig").splitlines()[0]


def test_export_respects_period(db) -> None:
    today = date.today()
    add_record(db, 1, MileageCreate(odometer=Decimal("3000"), event_date=today))
    result = export_excel(
        db,
        ExportRequest(
            vehicle_id=1,
            period="custom",
            from_date=today - timedelta(days=1),
            to_date=today,
        ),
    )

    workbook = load_workbook(resolve_export_path(result["filename"]))
    try:
        mileage = workbook["Mileage"]
        values = [cell.value for row in mileage.iter_rows() for cell in row]
        assert 3000 in values or 3000.0 in values
        assert 2500 not in values and 2500.0 not in values
    finally:
        workbook.close()
