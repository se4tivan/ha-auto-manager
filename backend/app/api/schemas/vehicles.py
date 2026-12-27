"""Vehicle schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import Field, field_validator, model_validator

from app.api.schemas.common import Odometer, ORMModel, Quantity


class VehicleBase(ORMModel):
    name: str | None = Field(default=None, max_length=120)
    make: str | None = Field(default=None, max_length=80)
    model: str | None = Field(default=None, max_length=80)
    year: int | None = Field(default=None, ge=1885, le=2100)
    vin: str | None = Field(default=None, max_length=32)
    registration_number: str | None = Field(default=None, max_length=32)
    engine_volume: Quantity | None = None
    engine_type: str | None = Field(default=None, max_length=40)
    transmission_type: str | None = Field(default=None, max_length=40)
    tank_capacity: Quantity | None = Field(default=None, ge=0)
    fuel_type: str | None = Field(default=None, max_length=32)
    initial_odometer: Odometer = Decimal("0")
    currency: str = Field(default="EUR", min_length=3, max_length=3)
    distance_unit: str = Field(default="km", max_length=10)
    fuel_unit: str = Field(default="L", max_length=10)
    notes: str | None = None
    is_active: bool = True

    @field_validator("currency")
    @classmethod
    def _upper_currency(cls, value: str) -> str:
        return value.upper()

    @model_validator(mode="after")
    def _name_or_make(self) -> VehicleBase:
        if not self.name and not (self.make and self.model):
            raise ValueError("Укажите название автомобиля или марку и модель")
        return self


class VehicleCreate(VehicleBase):
    pass


class VehicleUpdate(ORMModel):
    name: str | None = Field(default=None, max_length=120)
    make: str | None = Field(default=None, max_length=80)
    model: str | None = Field(default=None, max_length=80)
    year: int | None = Field(default=None, ge=1885, le=2100)
    vin: str | None = Field(default=None, max_length=32)
    registration_number: str | None = Field(default=None, max_length=32)
    engine_volume: Quantity | None = None
    engine_type: str | None = None
    transmission_type: str | None = None
    tank_capacity: Quantity | None = Field(default=None, ge=0)
    fuel_type: str | None = Field(default=None, max_length=32)
    initial_odometer: Odometer | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    distance_unit: str | None = None
    fuel_unit: str | None = None
    notes: str | None = None
    is_active: bool | None = None


class VehicleRead(ORMModel):
    id: int
    name: str
    make: str | None
    model: str | None
    year: int | None
    vin: str | None
    registration_number: str | None
    engine_volume: Quantity | None
    engine_type: str | None
    transmission_type: str | None
    tank_capacity: Quantity | None
    fuel_type: str | None
    initial_odometer: Odometer
    current_odometer: Odometer
    currency: str
    distance_unit: str
    fuel_unit: str
    notes: str | None
    is_active: bool
    created_at: datetime
    updated_at: datetime


class VehicleDetail(VehicleRead):
    stats: dict = Field(default_factory=dict)
    last_event_date: date | None = None
