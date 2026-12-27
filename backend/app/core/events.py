"""Small event helpers.

The backend records the events it emits so Home Assistant (or another client)
can poll/consume them.  Home Assistant also fires its own events for services.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any

EVENT_REFUELING_ADDED = "auto_manager_refueling_added"
EVENT_OIL_CHANGED = "auto_manager_oil_changed"
EVENT_MAINTENANCE_ADDED = "auto_manager_maintenance_added"
EVENT_REPAIR_ADDED = "auto_manager_repair_added"
EVENT_MILEAGE_UPDATED = "auto_manager_mileage_updated"
EVENT_MAINTENANCE_DUE = "auto_manager_maintenance_due"
EVENT_EXPORT_COMPLETED = "auto_manager_export_completed"

HA_EVENTS = {
    "refueling": EVENT_REFUELING_ADDED,
    "oil_change": EVENT_OIL_CHANGED,
    "maintenance": EVENT_MAINTENANCE_ADDED,
    "repair": EVENT_REPAIR_ADDED,
    "mileage": EVENT_MILEAGE_UPDATED,
}


def event_payload(event: str, **data: Any) -> dict[str, Any]:
    return {"event": event, "timestamp": datetime.now(UTC).isoformat(), **data}
