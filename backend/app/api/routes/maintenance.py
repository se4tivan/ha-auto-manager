"""Oil changes, maintenance, repairs and schedule endpoints."""

from __future__ import annotations

from datetime import date

from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.schemas.common import Message, Page
from app.api.schemas.maintenance import (
    MaintenanceCreate,
    MaintenanceRead,
    MaintenanceUpdate,
    OilChangeCreate,
    OilChangeRead,
    OilChangeUpdate,
    RepairCreate,
    RepairRead,
    RepairUpdate,
    ScheduleCreate,
    ScheduleRead,
    ScheduleStatus,
    ScheduleUpdate,
)
from app.core.security import require_api_key
from app.maintenance.manager import (
    add_maintenance,
    add_oil_change,
    add_repair,
    add_schedule,
    delete_maintenance,
    delete_oil_change,
    delete_repair,
    delete_schedule,
    get_oil_status,
    list_maintenance,
    list_oil_changes,
    list_repairs,
    list_schedules,
    schedule_statuses,
    update_maintenance,
    update_oil_change,
    update_repair,
    update_schedule,
)
from app.storage.database import get_db

router = APIRouter(
    prefix="/vehicles/{vehicle_id}",
    tags=["maintenance"],
    dependencies=[Depends(require_api_key)],
)


# ------------------------------------------------------------------- oil changes


@router.get("/oil", response_model=Page[OilChangeRead])
def get_oil_changes(
    vehicle_id: int,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[OilChangeRead]:
    rows, total = list_oil_changes(
        session,
        vehicle_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
    return Page[OilChangeRead](
        items=[OilChangeRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/oil", response_model=OilChangeRead, status_code=status.HTTP_201_CREATED)
def post_oil_change(
    vehicle_id: int, payload: OilChangeCreate, session: Session = Depends(get_db)
) -> OilChangeRead:
    record = add_oil_change(session, vehicle_id, payload)
    session.commit()
    return OilChangeRead.model_validate(record)


@router.get("/oil/status")
def get_oil_change_status(vehicle_id: int, session: Session = Depends(get_db)) -> dict:
    return get_oil_status(session, vehicle_id)


@router.patch("/oil/{record_id}", response_model=OilChangeRead)
def patch_oil_change(
    vehicle_id: int,
    record_id: int,
    payload: OilChangeUpdate,
    session: Session = Depends(get_db),
) -> OilChangeRead:
    record = update_oil_change(
        session, vehicle_id, record_id, payload.model_dump(exclude_unset=True)
    )
    session.commit()
    return OilChangeRead.model_validate(record)


@router.delete("/oil/{record_id}", response_model=Message)
def remove_oil_change(
    vehicle_id: int, record_id: int, session: Session = Depends(get_db)
) -> Message:
    delete_oil_change(session, vehicle_id, record_id)
    session.commit()
    return Message(message="Замена масла удалена, действие записано в аудит")


# ------------------------------------------------------------------- maintenance


@router.get("/maintenance", response_model=Page[MaintenanceRead])
def get_maintenance(
    vehicle_id: int,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[MaintenanceRead]:
    rows, total = list_maintenance(
        session,
        vehicle_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
    return Page[MaintenanceRead](
        items=[MaintenanceRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/maintenance", response_model=MaintenanceRead, status_code=status.HTTP_201_CREATED)
def post_maintenance(
    vehicle_id: int, payload: MaintenanceCreate, session: Session = Depends(get_db)
) -> MaintenanceRead:
    record = add_maintenance(session, vehicle_id, payload)
    session.commit()
    return MaintenanceRead.model_validate(record)


@router.patch("/maintenance/{record_id}", response_model=MaintenanceRead)
def patch_maintenance(
    vehicle_id: int,
    record_id: int,
    payload: MaintenanceUpdate,
    session: Session = Depends(get_db),
) -> MaintenanceRead:
    record = update_maintenance(
        session, vehicle_id, record_id, payload.model_dump(exclude_unset=True)
    )
    session.commit()
    return MaintenanceRead.model_validate(record)


@router.delete("/maintenance/{record_id}", response_model=Message)
def remove_maintenance(
    vehicle_id: int, record_id: int, session: Session = Depends(get_db)
) -> Message:
    delete_maintenance(session, vehicle_id, record_id)
    session.commit()
    return Message(message="Обслуживание удалено, действие записано в аудит")


# ----------------------------------------------------------------------- repairs


@router.get("/repairs", response_model=Page[RepairRead])
def get_repairs(
    vehicle_id: int,
    from_date: date | None = None,
    to_date: date | None = None,
    limit: int = Query(default=100, ge=1, le=1000),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_db),
) -> Page[RepairRead]:
    rows, total = list_repairs(
        session,
        vehicle_id,
        from_date=from_date,
        to_date=to_date,
        limit=limit,
        offset=offset,
    )
    return Page[RepairRead](
        items=[RepairRead.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.post("/repairs", response_model=RepairRead, status_code=status.HTTP_201_CREATED)
def post_repair(
    vehicle_id: int, payload: RepairCreate, session: Session = Depends(get_db)
) -> RepairRead:
    record = add_repair(session, vehicle_id, payload)
    session.commit()
    return RepairRead.model_validate(record)


@router.patch("/repairs/{record_id}", response_model=RepairRead)
def patch_repair(
    vehicle_id: int,
    record_id: int,
    payload: RepairUpdate,
    session: Session = Depends(get_db),
) -> RepairRead:
    record = update_repair(session, vehicle_id, record_id, payload.model_dump(exclude_unset=True))
    session.commit()
    return RepairRead.model_validate(record)


@router.delete("/repairs/{record_id}", response_model=Message)
def remove_repair(vehicle_id: int, record_id: int, session: Session = Depends(get_db)) -> Message:
    delete_repair(session, vehicle_id, record_id)
    session.commit()
    return Message(message="Ремонт удалён, действие записано в аудит")


# --------------------------------------------------------------------- schedules


@router.get("/schedules", response_model=list[ScheduleRead])
def get_schedules(
    vehicle_id: int,
    include_inactive: bool = True,
    session: Session = Depends(get_db),
) -> list[ScheduleRead]:
    rows = list_schedules(session, vehicle_id, include_inactive=include_inactive)
    return [ScheduleRead.model_validate(row) for row in rows]


@router.post("/schedules", response_model=ScheduleRead, status_code=status.HTTP_201_CREATED)
def post_schedule(
    vehicle_id: int, payload: ScheduleCreate, session: Session = Depends(get_db)
) -> ScheduleRead:
    schedule = add_schedule(session, vehicle_id, payload)
    session.commit()
    return ScheduleRead.model_validate(schedule)


@router.patch("/schedules/{schedule_id}", response_model=ScheduleRead)
def patch_schedule(
    vehicle_id: int,
    schedule_id: int,
    payload: ScheduleUpdate,
    session: Session = Depends(get_db),
) -> ScheduleRead:
    schedule = update_schedule(session, vehicle_id, schedule_id, payload)
    session.commit()
    return ScheduleRead.model_validate(schedule)


@router.delete("/schedules/{schedule_id}", response_model=Message)
def remove_schedule(
    vehicle_id: int, schedule_id: int, session: Session = Depends(get_db)
) -> Message:
    delete_schedule(session, vehicle_id, schedule_id)
    session.commit()
    return Message(message="Плановое обслуживание удалено, действие записано в аудит")


@router.get("/reminders", response_model=list[ScheduleStatus])
def get_reminders(
    vehicle_id: int, include_ok: bool = True, session: Session = Depends(get_db)
) -> list[ScheduleStatus]:
    rows = schedule_statuses(session, vehicle_id, include_ok=include_ok)
    return [ScheduleStatus.model_validate(row) for row in rows]
