"""Expense endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.schemas.common import Message, Page
from app.api.schemas.expenses import ExpenseCreate, ExpenseRead, ExpenseSummary, ExpenseUpdate
from app.core.security import require_api_key
from app.expenses.manager import (
    add_expense,
    delete_expense,
    list_expenses,
    summary,
    update_expense,
)
from app.storage.database import get_db

router = APIRouter(dependencies=[Depends(require_api_key)], tags=["expenses"])


@router.get("/vehicles/{vehicle_id}/expenses", response_model=Page[ExpenseRead])
def get_vehicle_expenses(
    vehicle_id: int,
    category: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = Query(default=200, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[ExpenseRead]:
    rows, total = list_expenses(
        session,
        vehicle_id=vehicle_id,
        category=category,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
    return Page[ExpenseRead](
        items=[ExpenseRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post(
    "/vehicles/{vehicle_id}/expenses",
    response_model=ExpenseRead,
    status_code=status.HTTP_201_CREATED,
)
def post_vehicle_expense(
    vehicle_id: int, payload: ExpenseCreate, session: Session = Depends(get_db)
) -> ExpenseRead:
    record = add_expense(session, vehicle_id, payload)
    session.commit()
    return ExpenseRead.model_validate(record)


@router.get("/vehicles/{vehicle_id}/expenses/summary", response_model=ExpenseSummary)
def get_vehicle_expense_summary(
    vehicle_id: int,
    period: str = "all",
    from_date: date | None = None,
    to_date: date | None = None,
    session: Session = Depends(get_db),
) -> ExpenseSummary:
    return ExpenseSummary.model_validate(
        summary(
            session,
            vehicle_id=vehicle_id,
            period=period,
            from_date=from_date,
            to_date=to_date,
        )
    )


@router.patch("/expenses/{expense_id}", response_model=ExpenseRead)
def patch_expense(
    expense_id: int, payload: ExpenseUpdate, session: Session = Depends(get_db)
) -> ExpenseRead:
    record = update_expense(session, expense_id, payload)
    session.commit()
    return ExpenseRead.model_validate(record)


@router.delete("/expenses/{expense_id}", response_model=Message)
def remove_expense(expense_id: int, session: Session = Depends(get_db)) -> Message:
    delete_expense(session, expense_id)
    session.commit()
    return Message(message="Расход удалён, действие записано в аудит")


@router.get("/expenses", response_model=Page[ExpenseRead])
def get_expenses(
    vehicle_id: int | None = None,
    category: str | None = None,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = Query(default=200, ge=1, le=5000),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[ExpenseRead]:
    rows, total = list_expenses(
        session,
        vehicle_id=vehicle_id,
        category=category,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
    return Page[ExpenseRead](
        items=[ExpenseRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )
