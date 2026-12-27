"""Mileage calculations."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.utils.date_utils import Period, month_key


def distance_between(first: Decimal | None, last: Decimal | None) -> Decimal:
    if first is None or last is None:
        return Decimal("0")
    return max(Decimal("0"), Decimal(last) - Decimal(first))


def distance_in_period(
    records: list[tuple[date, Decimal]], period: Period, initial: Decimal
) -> Decimal:
    """Distance driven inside a period.

    The baseline is the last odometer reading before the period (or the vehicle's
    initial odometer).  The endpoint is the last reading inside the period.
    """

    ordered = sorted(records, key=lambda item: (item[0], item[1]))
    if period.start is None and period.end is None:
        if len(ordered) < 2:
            return Decimal("0")
        return max(
            Decimal("0"), max(item[1] for item in ordered) - min(item[1] for item in ordered)
        )
    baseline: Decimal | None = None
    last_inside: Decimal | None = None
    for event_date, odometer in ordered:
        value = Decimal(odometer)
        if period.start and event_date < period.start:
            baseline = value if baseline is None else max(baseline, value)
            continue
        if period.end and event_date > period.end:
            continue
        last_inside = value if last_inside is None else max(last_inside, value)
    if last_inside is None:
        return Decimal("0")
    start_value = baseline if baseline is not None else Decimal(initial)
    return max(Decimal("0"), last_inside - start_value)


def monthly_distances(records: list[tuple[date, Decimal]], initial: Decimal) -> dict[str, Decimal]:
    ordered = sorted(records, key=lambda item: (item[0], item[1]))
    result: dict[str, Decimal] = {}
    previous = Decimal(initial)
    seen: dict[str, Decimal] = {}
    for event_date, odometer in ordered:
        key = month_key(event_date)
        seen[key] = max(seen.get(key, Decimal("0")), Decimal(odometer))
    for key in sorted(seen):
        current = seen[key]
        result[key] = max(Decimal("0"), current - previous)
        previous = max(previous, current)
    return result


def average_daily(distance: Decimal, days: int) -> Decimal | None:
    if days <= 0:
        return None
    return (distance / days).quantize(Decimal("0.1"))
