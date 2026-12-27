"""Unified expense ledger helpers.

Fuel, oil, maintenance and repair events mirror their cost here.  The unique
``(source_type, source_id)`` constraint makes double counting impossible.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.storage.models import ExpenseRecord
from app.utils.decimal_utils import money, odo


def upsert_source_expense(
    session: Session,
    *,
    vehicle_id: int,
    source_type: str,
    source_id: int,
    event_date: date,
    category: str,
    amount: Decimal,
    currency: str,
    odometer: Decimal | None = None,
    description: str | None = None,
) -> ExpenseRecord:
    record = session.scalar(
        select(ExpenseRecord).where(
            ExpenseRecord.source_type == source_type,
            ExpenseRecord.source_id == source_id,
        )
    )
    if record is None:
        record = ExpenseRecord(
            vehicle_id=vehicle_id,
            source_type=source_type,
            source_id=source_id,
            event_date=event_date,
            category=category,
            amount=money(amount),
            currency=currency.upper(),
            odometer=odo(odometer) if odometer is not None else None,
            description=description,
        )
        session.add(record)
    else:
        record.vehicle_id = vehicle_id
        record.event_date = event_date
        record.category = category
        record.amount = money(amount)
        record.currency = currency.upper()
        record.odometer = odo(odometer) if odometer is not None else None
        record.description = description
    session.flush()
    return record


def delete_source_expense(session: Session, source_type: str, source_id: int) -> None:
    record = session.scalar(
        select(ExpenseRecord).where(
            ExpenseRecord.source_type == source_type,
            ExpenseRecord.source_id == source_id,
        )
    )
    if record is not None:
        session.delete(record)
        session.flush()
