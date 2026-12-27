"""Fuel consumption calculations (full-tank and manual methods)."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import TypedDict

from app.storage.models import FuelRecord
from app.utils.decimal_utils import consumption, money, price, qty


class IntervalAggregate(TypedDict):
    average: Decimal | None
    last: Decimal | None
    min: Decimal | None
    max: Decimal | None
    has_reliable: bool


class FuelTotals(TypedDict):
    total_liters: Decimal
    total_cost: Decimal
    average_price: Decimal | None
    distance: Decimal
    count: int


@dataclass(frozen=True)
class Interval:
    from_record_id: int
    to_record_id: int
    from_odometer: Decimal
    to_odometer: Decimal
    distance: Decimal
    liters: Decimal
    consumption: Decimal
    date: date
    is_reliable: bool


def full_tank_intervals(records: list[FuelRecord]) -> list[Interval]:
    """Build full-to-full intervals.

    Method A: distance between two full tanks, liters = sum of all refuels after
    the previous full tank up to and including the current one.  Partial refuels
    are included in the sum but do not close an interval themselves.  An interval
    is unreliable if any included record is marked ``missed_previous`` or if the
    odometer is not strictly increasing.
    """

    ordered = sorted(records, key=lambda record: (record.event_date, record.id or 0))
    intervals: list[Interval] = []
    previous_full: FuelRecord | None = None
    pending: list[FuelRecord] = []

    for record in ordered:
        if record.odometer is None or record.liters is None:
            continue
        if previous_full is None:
            pending = [record]
            if record.is_full_tank:
                previous_full = record
                pending = []
            continue

        pending.append(record)
        if record.odometer <= previous_full.odometer:
            if record.is_full_tank:
                previous_full = record
                pending = []
            continue
        if not record.is_full_tank:
            continue

        distance = Decimal(record.odometer) - Decimal(previous_full.odometer)
        liters = sum((Decimal(item.liters) for item in pending), Decimal("0"))
        value = consumption(liters, distance)
        reliable = bool(value is not None) and not any(item.missed_previous for item in pending)
        if value is not None:
            intervals.append(
                Interval(
                    from_record_id=previous_full.id,
                    to_record_id=record.id,
                    from_odometer=Decimal(previous_full.odometer),
                    to_odometer=Decimal(record.odometer),
                    distance=distance,
                    liters=qty(liters),
                    consumption=value,
                    date=record.event_date,
                    is_reliable=reliable,
                )
            )
        previous_full = record
        pending = []

    return intervals


def aggregate_intervals(intervals: list[Interval]) -> IntervalAggregate:
    reliable = [item for item in intervals if item.is_reliable]
    if not reliable:
        return {
            "average": None,
            "last": None,
            "min": None,
            "max": None,
            "has_reliable": False,
        }
    total_liters = sum((item.liters for item in reliable), Decimal("0"))
    total_distance = sum((item.distance for item in reliable), Decimal("0"))
    values = [item.consumption for item in reliable]
    return {
        "average": consumption(total_liters, total_distance),
        "last": reliable[-1].consumption,
        "min": min(values),
        "max": max(values),
        "has_reliable": True,
    }


def fuel_totals(records: list[FuelRecord]) -> FuelTotals:
    total_liters = sum((Decimal(item.liters) for item in records), Decimal("0"))
    total_cost = sum((Decimal(item.total_cost) for item in records), Decimal("0"))
    average_price = price(total_cost / total_liters) if total_liters > 0 else None
    odometers = [Decimal(item.odometer) for item in records if item.odometer is not None]
    distance = (max(odometers) - min(odometers)) if len(odometers) >= 2 else Decimal("0")
    return {
        "total_liters": qty(total_liters),
        "total_cost": money(total_cost),
        "average_price": average_price,
        "distance": distance,
        "count": len(records),
    }
