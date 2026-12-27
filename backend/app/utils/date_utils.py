"""Date and period helpers (no external dependencies)."""

from __future__ import annotations

import calendar
from dataclasses import dataclass
from datetime import date, timedelta


@dataclass(frozen=True)
class Period:
    start: date | None
    end: date | None
    label: str

    def contains(self, value: date) -> bool:
        if self.start and value < self.start:
            return False
        return not (self.end and value > self.end)


def today() -> date:
    return date.today()


def month_bounds(anchor: date | None = None) -> tuple[date, date]:
    anchor = anchor or today()
    start = anchor.replace(day=1)
    last_day = calendar.monthrange(anchor.year, anchor.month)[1]
    return start, anchor.replace(day=last_day)


def year_bounds(anchor: date | None = None) -> tuple[date, date]:
    anchor = anchor or today()
    return date(anchor.year, 1, 1), date(anchor.year, 12, 31)


def add_months(value: date, months: int) -> date:
    month_index = value.month - 1 + months
    year = value.year + month_index // 12
    month = month_index % 12 + 1
    day = min(value.day, calendar.monthrange(year, month)[1])
    return date(year, month, day)


def resolve_period(period: str | None, from_date: date | None, to_date: date | None) -> Period:
    period = (period or "all").lower()
    anchor = today()
    if period == "month":
        start, end = month_bounds(anchor)
        return Period(start, end, "Текущий месяц")
    if period == "prev_month":
        prev = add_months(anchor.replace(day=1), -1)
        start, end = month_bounds(prev)
        return Period(start, end, "Предыдущий месяц")
    if period == "year":
        start, end = year_bounds(anchor)
        return Period(start, end, "Текущий год")
    if period == "prev_year":
        start, end = year_bounds(date(anchor.year - 1, 1, 1))
        return Period(start, end, "Предыдущий год")
    if period == "3m":
        return Period(add_months(anchor, -3), anchor, "Последние 3 месяца")
    if period == "6m":
        return Period(add_months(anchor, -6), anchor, "Последние 6 месяцев")
    if period == "12m":
        return Period(add_months(anchor, -12), anchor, "Последние 12 месяцев")
    if period == "custom":
        return Period(from_date, to_date, "Произвольный период")
    return Period(from_date, to_date, "За всё время")


def days_between(start: date, end: date) -> int:
    return (end - start).days


def next_date_by_months(value: date, months: int) -> date:
    return add_months(value, months)


def period_dates(period: str) -> tuple[date, date]:
    resolved = resolve_period(period, None, None)
    return resolved.start or date.min, resolved.end or date.max


def month_key(value: date) -> str:
    return f"{value.year:04d}-{value.month:02d}"


def date_range_days(start: date, end: date) -> list[date]:
    return [start + timedelta(days=offset) for offset in range((end - start).days + 1)]
