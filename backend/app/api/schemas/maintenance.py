"""Oil change, maintenance and repair schemas."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal

from pydantic import Field, model_validator

from app.api.schemas.common import Money, Odometer, ORMModel, Quantity


class ServiceItemBase(ORMModel):
    name: str = Field(min_length=1, max_length=160)
    part_number: str | None = Field(default=None, max_length=80)
    quantity: Quantity = Field(default=Decimal("1"), gt=0)
    unit_price: Money = Field(default=Decimal("0"), ge=0)
    amount: Money | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def _amount(self) -> ServiceItemBase:
        if self.amount is None:
            self.amount = (self.quantity * self.unit_price).quantize(Decimal("0.01"))
        return self


class ServiceItemRead(ServiceItemBase):
    id: int


class OilChangeCreate(ORMModel):
    event_date: date = Field(default_factory=date.today)
    odometer: Odometer = Field(ge=0)
    brand: str | None = None
    oil_name: str | None = None
    viscosity: str | None = None
    volume_l: Quantity | None = Field(default=None, ge=0)
    oil_cost: Money = Field(default=Decimal("0"), ge=0)
    filter_cost: Money = Field(default=Decimal("0"), ge=0)
    labor_cost: Money = Field(default=Decimal("0"), ge=0)
    total_cost: Money | None = Field(default=None, ge=0)
    currency: str | None = None
    service_provider_id: int | None = None
    service_name: str | None = None
    note: str | None = None
    interval_km: Odometer | None = Field(default=None, gt=0)
    interval_months: int | None = Field(default=None, gt=0)
    next_odometer: Odometer | None = Field(default=None, ge=0)
    next_date: date | None = None


class OilChangeUpdate(ORMModel):
    event_date: date | None = None
    odometer: Odometer | None = Field(default=None, ge=0)
    brand: str | None = None
    oil_name: str | None = None
    viscosity: str | None = None
    volume_l: Quantity | None = Field(default=None, ge=0)
    oil_cost: Money | None = Field(default=None, ge=0)
    filter_cost: Money | None = Field(default=None, ge=0)
    labor_cost: Money | None = Field(default=None, ge=0)
    total_cost: Money | None = Field(default=None, ge=0)
    currency: str | None = None
    service_provider_id: int | None = None
    service_name: str | None = None
    note: str | None = None
    interval_km: Odometer | None = Field(default=None, gt=0)
    interval_months: int | None = Field(default=None, gt=0)
    next_odometer: Odometer | None = Field(default=None, ge=0)
    next_date: date | None = None


class OilChangeRead(ORMModel):
    id: int
    vehicle_id: int
    event_date: date
    odometer: Odometer
    brand: str | None
    oil_name: str | None
    viscosity: str | None
    volume_l: Quantity | None
    oil_cost: Money
    filter_cost: Money
    labor_cost: Money
    total_cost: Money
    currency: str
    service_provider_id: int | None
    service_name: str | None
    note: str | None
    interval_km: Odometer | None
    interval_months: int | None
    next_odometer: Odometer | None
    next_date: date | None
    created_at: datetime
    updated_at: datetime


class MaintenanceCreate(ORMModel):
    title: str = Field(min_length=1, max_length=160)
    category: str = Field(default="maintenance", max_length=40)
    event_date: date = Field(default_factory=date.today)
    odometer: Odometer = Field(ge=0)
    parts_cost: Money = Field(default=Decimal("0"), ge=0)
    labor_cost: Money = Field(default=Decimal("0"), ge=0)
    total_cost: Money | None = Field(default=None, ge=0)
    currency: str | None = None
    service_provider_id: int | None = None
    service_name: str | None = None
    note: str | None = None
    items: list[ServiceItemBase] = Field(default_factory=list)


class MaintenanceRead(ORMModel):
    id: int
    vehicle_id: int
    category: str
    title: str
    event_date: date
    odometer: Odometer
    parts_cost: Money
    labor_cost: Money
    total_cost: Money
    currency: str
    service_provider_id: int | None
    service_name: str | None
    note: str | None
    items: list[ServiceItemRead] = Field(default_factory=list)
    created_at: datetime
    updated_at: datetime


class MaintenanceUpdate(ORMModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    category: str | None = Field(default=None, max_length=40)
    event_date: date | None = None
    odometer: Odometer | None = Field(default=None, ge=0)
    parts_cost: Money | None = Field(default=None, ge=0)
    labor_cost: Money | None = Field(default=None, ge=0)
    total_cost: Money | None = Field(default=None, ge=0)
    currency: str | None = None
    service_provider_id: int | None = None
    service_name: str | None = None
    note: str | None = None
    items: list[ServiceItemBase] | None = None


class RepairCreate(MaintenanceCreate):
    description: str | None = None


class RepairUpdate(MaintenanceUpdate):
    description: str | None = None


class RepairRead(MaintenanceRead):
    description: str | None = None


class ScheduleBase(ORMModel):
    title: str = Field(min_length=1, max_length=160)
    category: str = Field(default="maintenance", max_length=40)
    interval_km: Odometer | None = Field(default=None, gt=0)
    interval_months: int | None = Field(default=None, gt=0)
    specific_date: date | None = None
    specific_odometer: Odometer | None = Field(default=None, ge=0)
    remind_before_km: Odometer = Field(default=Decimal("500"), ge=0)
    remind_before_days: int = Field(default=30, ge=0)
    last_service_date: date | None = None
    last_odometer: Odometer | None = Field(default=None, ge=0)
    is_active: bool = True
    note: str | None = None

    @model_validator(mode="after")
    def _has_condition(self) -> ScheduleBase:
        if not any(
            (
                self.interval_km,
                self.interval_months,
                self.specific_date,
                self.specific_odometer,
            )
        ):
            raise ValueError("Задайте хотя бы один интервал или конкретную дату/пробег")
        return self


class ScheduleCreate(ScheduleBase):
    pass


class ScheduleUpdate(ORMModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)
    category: str | None = None
    interval_km: Odometer | None = Field(default=None, gt=0)
    interval_months: int | None = Field(default=None, gt=0)
    specific_date: date | None = None
    specific_odometer: Odometer | None = Field(default=None, ge=0)
    remind_before_km: Odometer | None = Field(default=None, ge=0)
    remind_before_days: int | None = Field(default=None, ge=0)
    last_service_date: date | None = None
    last_odometer: Odometer | None = Field(default=None, ge=0)
    is_active: bool | None = None
    note: str | None = None


class ScheduleRead(ORMModel):
    id: int
    vehicle_id: int
    title: str
    category: str
    interval_km: Odometer | None
    interval_months: int | None
    specific_date: date | None
    specific_odometer: Odometer | None
    remind_before_km: Odometer
    remind_before_days: int
    last_service_date: date | None
    last_odometer: Odometer | None
    is_active: bool
    note: str | None


class ScheduleStatus(ORMModel):
    schedule: ScheduleRead
    status: str
    due_date: date | None
    due_odometer: Odometer | None
    remaining_km: Odometer | None
    remaining_days: int | None
    message: str
