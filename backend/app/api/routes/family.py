"""Family overview, comparison, reminders and audit endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.api.schemas.common import Page
from app.api.schemas.expenses import ExpenseSummary
from app.api.schemas.reports import AuditEntry, FamilyOverview
from app.core.security import require_api_key
from app.expenses.manager import compare_vehicles, summary
from app.maintenance.reminders import all_due, sync_reminders
from app.reports.statistics import audit_entries, family_statistics, overview
from app.storage.database import get_db

router = APIRouter(dependencies=[Depends(require_api_key)], tags=["family"])


@router.get("/family/statistics")
def get_family_statistics(
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session = Depends(get_db),
) -> dict:
    return family_statistics(session, period=period, from_date=from_date, to_date=to_date)


@router.get("/family/overview", response_model=FamilyOverview)
def get_family_overview(session: Session = Depends(get_db)) -> FamilyOverview:
    return FamilyOverview.model_validate(overview(session))


@router.get("/family/expenses")
def get_family_expenses(
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session = Depends(get_db),
) -> ExpenseSummary:
    return ExpenseSummary.model_validate(
        summary(session, period=period, from_date=from_date, to_date=to_date)
    )


@router.get("/family/comparison")
def get_comparison(
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    vehicle_ids: list[int] | None = Query(default=None),
    session: Session = Depends(get_db),
) -> list[dict]:
    return compare_vehicles(
        session,
        period=period,
        from_date=from_date,
        to_date=to_date,
        vehicle_ids=vehicle_ids,
    )


@router.get("/family/reminders")
def get_family_reminders(
    include_soon: bool = True, session: Session = Depends(get_db)
) -> list[dict]:
    return [
        {
            "vehicle_id": item["vehicle_id"],
            "title": item["title"],
            "status": item["status"],
            "message": item["message"],
            "due_date": item["due_date"].isoformat() if item["due_date"] else None,
            "due_odometer": float(item["due_odometer"])
            if item["due_odometer"] is not None
            else None,
            "remaining_km": float(item["remaining_km"])
            if item["remaining_km"] is not None
            else None,
            "remaining_days": item["remaining_days"],
        }
        for item in all_due(session, include_soon=include_soon)
    ]


@router.post("/family/reminders/sync")
def post_sync_reminders(session: Session = Depends(get_db)) -> dict:
    created = sync_reminders(session)
    session.commit()
    return {
        "created": len(created),
        "due": len(all_due(session, include_soon=True)),
    }


@router.get("/audit", response_model=Page[AuditEntry])
def get_audit(
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[AuditEntry]:
    rows, total = audit_entries(session, limit=limit, offset=offset)
    return Page[AuditEntry](
        items=[AuditEntry.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
