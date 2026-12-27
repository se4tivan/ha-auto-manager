"""Mileage schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import Field

from app.api.schemas.common import Odometer, ORMModel


class MileageCreate(ORMModel):
    event_date: date = Field(default_factory=date.today)
    odometer: Odometer = Field(ge=0)
    source: str = Field(default="manual", max_length=32)
    note: str | None = None
    allow_decrease: bool = False


class MileageUpdate(ORMModel):
    event_date: date | None = None
    odometer: Odometer | None = Field(default=None, ge=0)
    source: str | None = None
    note: str | None = None
    allow_decrease: bool = False


class MileageRead(ORMModel):
    id: int
    vehicle_id: int
    event_date: date
    odometer: Odometer
    source: str
    note: str | None
    created_at: datetime
    updated_at: datetime


class MileageAddResult(ORMModel):
    record: MileageRead
    current_odometer: Odometer
    warnings: list[str] = Field(default_factory=list)
