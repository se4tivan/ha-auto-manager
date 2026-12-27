"""Expense and settings schemas."""

from __future__ import annotations

from datetime import date, datetime

from pydantic import Field

from app.api.schemas.common import Money, Odometer, ORMModel


class ExpenseCreate(ORMModel):
    event_date: date = Field(default_factory=date.today)
    odometer: Odometer | None = Field(default=None, ge=0)
    category: str = Field(min_length=1, max_length=40)
    amount: Money = Field(gt=0)
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    description: str | None = Field(default=None, max_length=255)
    note: str | None = None


class ExpenseUpdate(ORMModel):
    event_date: date | None = None
    odometer: Odometer | None = Field(default=None, ge=0)
    category: str | None = None
    amount: Money | None = Field(default=None, gt=0)
    currency: str | None = None
    description: str | None = None
    note: str | None = None


class ExpenseRead(ORMModel):
    id: int
    vehicle_id: int
    event_date: date
    odometer: Odometer | None
    category: str
    amount: Money
    currency: str
    description: str | None
    note: str | None
    source_type: str
    source_id: int | None
    created_at: datetime
    updated_at: datetime


class SettingsRead(ORMModel):
    currency: str
    language: str
    distance_unit: str
    fuel_unit: str
    consumption_unit: str
    timezone: str


class SettingsUpdate(ORMModel):
    currency: str | None = Field(default=None, min_length=3, max_length=3)
    language: str | None = Field(default=None, pattern="^(ru|en)$")
    distance_unit: str | None = Field(default=None, max_length=10)
    fuel_unit: str | None = Field(default=None, max_length=10)
    consumption_unit: str | None = Field(default=None, max_length=20)
    timezone: str | None = Field(default=None, max_length=64)


class CurrencyTotal(ORMModel):
    currency: str
    amount: Money


class ExpenseSummary(ORMModel):
    vehicle_id: int | None
    period: str
    total: Money
    currency: str
    by_currency: list[CurrencyTotal]
    by_category: dict[str, Money]
    by_month: dict[str, Money]
    mixed_currency: bool
    expense_count: int
    cost_per_km: Money | None
    distance: Odometer


class SettingsDocument(ORMModel):
    settings: SettingsRead
    defaults: dict[str, str] = Field(default_factory=dict)
