"""Reporting, documents, backup and system schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import Field

from app.api.schemas.common import Money, Odometer, ORMModel


class ExportRequest(ORMModel):
    vehicle_id: int | None = None
    period: str = Field(default="all")
    from_date: date | None = None
    to_date: date | None = None
    include_attachments: bool = False


class ExportResult(ORMModel):
    filename: str
    download_url: str
    expires_at: datetime
    size_bytes: int
    sheets: list[str] = Field(default_factory=list)


class AttachmentRead(ORMModel):
    id: int
    vehicle_id: int | None
    event_type: str | None
    event_id: int | None
    original_name: str
    mime_type: str
    size_bytes: int
    sha256: str
    created_at: datetime
    download_url: str | None = None


class BackupInfo(ORMModel):
    filename: str
    size_bytes: int
    created_at: datetime
    sha256: str
    download_url: str | None = None


class RestoreRequest(ORMModel):
    filename: str = Field(min_length=1)
    confirm: bool = False


class HealthResponse(ORMModel):
    status: str
    version: str
    database: str
    vehicles: int
    auth_enabled: bool
    time: datetime


class VehicleStatistics(ORMModel):
    vehicle: dict
    mileage: dict
    fuel: dict
    expenses: dict
    maintenance: dict
    reminders: list[dict] = Field(default_factory=list)
    generated_at: datetime


class FamilyStatistics(ORMModel):
    vehicles: list[dict]
    totals: dict
    comparison: list[dict]
    expenses: dict
    reminders: list[dict] = Field(default_factory=list)
    generated_at: datetime


class AuditEntry(ORMModel):
    id: int
    entity: str
    entity_id: int
    action: str
    actor: str
    created_at: datetime


class FamilyOverview(ORMModel):
    vehicles_count: int
    total_mileage: Odometer
    total_expenses: Money
    monthly_expenses: Money
    currency: str
