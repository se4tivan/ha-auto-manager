"""Fuel schemas."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal

from pydantic import Field, model_validator

from app.api.schemas.common import Money, Odometer, ORMModel, Price, Quantity
from app.utils.decimal_utils import money, price


class FuelCreate(ORMModel):
    event_date: date = Field(default_factory=date.today)
    event_time: time | None = None
    odometer: Odometer = Field(ge=0)
    liters: Quantity = Field(gt=0)
    price_per_liter: Price | None = Field(default=None, ge=0)
    total_cost: Money | None = Field(default=None, ge=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    fuel_type: str | None = Field(default=None, max_length=32)
    station_id: int | None = None
    station_name: str | None = Field(default=None, max_length=120)
    is_full_tank: bool = True
    missed_previous: bool = False
    note: str | None = None
    allow_decrease: bool = False

    @model_validator(mode="after")
    def _cost_or_price(self) -> FuelCreate:
        if self.price_per_liter is None and self.total_cost is None:
            raise ValueError("Укажите цену за литр или общую стоимость")
        if self.price_per_liter is None:
            assert self.total_cost is not None
            self.price_per_liter = price(self.total_cost / self.liters)
        if self.total_cost is None:
            assert self.price_per_liter is not None
            self.total_cost = money(self.liters * self.price_per_liter)
        elif self.price_per_liter is not None:
            expected = money(self.liters * self.price_per_liter)
            if abs(expected - self.total_cost) > Decimal("0.05"):
                raise ValueError("Стоимость не соответствует количеству литров и цене за литр")
        if self.currency:
            self.currency = self.currency.upper()
        return self


class FuelUpdate(ORMModel):
    event_date: date | None = None
    odometer: Odometer | None = Field(default=None, ge=0)
    liters: Quantity | None = Field(default=None, gt=0)
    price_per_liter: Price | None = Field(default=None, ge=0)
    total_cost: Money | None = Field(default=None, ge=0)
    currency: str | None = None
    fuel_type: str | None = None
    station_name: str | None = None
    is_full_tank: bool | None = None
    missed_previous: bool | None = None
    note: str | None = None
    allow_decrease: bool = False


class FuelRead(ORMModel):
    id: int
    vehicle_id: int
    event_date: date
    event_time: time | None
    odometer: Odometer
    liters: Quantity
    price_per_liter: Price
    total_cost: Money
    currency: str
    fuel_type: str | None
    station_id: int | None
    station_name: str | None
    is_full_tank: bool
    missed_previous: bool
    note: str | None
    created_at: datetime
    updated_at: datetime


class ConsumptionInterval(ORMModel):
    from_record_id: int
    to_record_id: int
    from_odometer: Odometer
    to_odometer: Odometer
    distance: Odometer
    liters: Quantity
    consumption: Quantity
    date: date
    is_reliable: bool


class FuelStats(ORMModel):
    vehicle_id: int
    period: str
    total_liters: Quantity
    total_cost: Money
    average_price_per_liter: Price | None
    average_consumption: Quantity | None
    last_consumption: Quantity | None
    min_consumption: Quantity | None
    max_consumption: Quantity | None
    cost_per_100km: Money | None
    cost_per_km: Price | None
    refuelings_count: int
    distance: Odometer
    has_reliable_consumption: bool
    note: str | None = None
