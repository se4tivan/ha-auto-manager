"""Expense aggregation helpers."""

from __future__ import annotations

from collections import defaultdict
from datetime import date
from decimal import Decimal

from app.storage.models import ExpenseRecord
from app.utils.date_utils import month_key
from app.utils.decimal_utils import money, price


def summarize(
    records: list[ExpenseRecord],
    *,
    base_currency: str,
    distance: Decimal,
    vehicle_id: int | None,
    period: str,
) -> dict:
    by_currency: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    by_category: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    by_month: dict[str, Decimal] = defaultdict(lambda: Decimal("0"))
    for record in records:
        amount = Decimal(record.amount)
        by_currency[record.currency] += amount
        if record.currency == base_currency:
            by_category[record.category] += amount
            by_month[month_key(record.event_date)] += amount
    total = money(by_currency.get(base_currency, Decimal("0")))
    cost_per_km = price(total / distance) if distance > 0 and total > 0 else None
    return {
        "vehicle_id": vehicle_id,
        "period": period,
        "total": float(total),
        "currency": base_currency,
        "by_currency": [
            {"currency": currency, "amount": float(money(amount))}
            for currency, amount in sorted(by_currency.items())
        ],
        "by_category": {
            category: float(money(amount)) for category, amount in sorted(by_category.items())
        },
        "by_month": {key: float(money(amount)) for key, amount in sorted(by_month.items())},
        "mixed_currency": any(currency != base_currency for currency in by_currency),
        "expense_count": len(records),
        "cost_per_km": float(cost_per_km) if cost_per_km is not None else None,
        "distance": float(distance),
    }


def comparison_rows(rows: list[dict]) -> list[dict]:
    """Normalize comparison rows so missing data is explicit, never invented."""

    result = []
    for row in rows:
        normalized = dict(row)
        normalized.setdefault("fuel_consumption", None)
        normalized["fuel_consumption_available"] = normalized.get("fuel_consumption") is not None
        result.append(normalized)
    return result


def period_label(period: str) -> str:
    labels = {
        "month": "Текущий месяц",
        "prev_month": "Предыдущий месяц",
        "3m": "Последние 3 месяца",
        "6m": "Последние 6 месяцев",
        "year": "Текущий год",
        "prev_year": "Предыдущий год",
        "all": "За всё время",
    }
    return labels.get(period, period)


def within(record_date: date, start: date | None, end: date | None) -> bool:
    if start and record_date < start:
        return False
    return not (end and record_date > end)
