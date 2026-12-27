"""Binary sensors for HA Auto Manager."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import AutoManagerCoordinator
from .entity import AutoManagerVehicleEntity


@dataclass(frozen=True, kw_only=True)
class VehicleBinarySensorDescription(BinarySensorEntityDescription):
    value_fn: Callable[[dict[str, Any], dict[str, Any]], bool]


VEHICLE_BINARY_SENSORS: tuple[VehicleBinarySensorDescription, ...] = (
    VehicleBinarySensorDescription(
        key="maintenance_due",
        translation_key="maintenance_due",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:clipboard-alert",
        value_fn=lambda stats, _: any(
            item.get("status") in {"overdue", "due_soon"} for item in stats.get("reminders", [])
        ),
    ),
    VehicleBinarySensorDescription(
        key="oil_change_due",
        translation_key="oil_change_due",
        device_class=BinarySensorDeviceClass.PROBLEM,
        icon="mdi:oil",
        value_fn=lambda stats, _: (
            stats.get("maintenance", {}).get("oil_status", {}).get("status")
            in {"overdue", "due_soon"}
        ),
    ),
    VehicleBinarySensorDescription(
        key="fuel_data_reliable",
        translation_key="fuel_data_reliable",
        icon="mdi:check-decagram",
        value_fn=lambda stats, _: bool(stats.get("fuel", {}).get("has_reliable_consumption")),
    ),
    VehicleBinarySensorDescription(
        key="has_data",
        translation_key="has_data",
        icon="mdi:database-check",
        value_fn=lambda stats, _: bool(stats.get("mileage", {}).get("readings_count")),
    ),
)


class AutoManagerVehicleBinarySensor(AutoManagerVehicleEntity, BinarySensorEntity):
    entity_description: VehicleBinarySensorDescription

    def __init__(
        self,
        coordinator: AutoManagerCoordinator,
        vehicle: dict[str, Any],
        description: VehicleBinarySensorDescription,
    ) -> None:
        super().__init__(coordinator, vehicle)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_vehicle_{self.vehicle_id}_{description.key}"

    @property
    def is_on(self) -> bool:
        try:
            return bool(self.entity_description.value_fn(self.statistics, self.vehicle))
        except (KeyError, TypeError, AttributeError):
            return False

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self.statistics
        return {
            "vehicle_id": self.vehicle_id,
            "vehicle": self.vehicle.get("name"),
            "oil_status": stats.get("maintenance", {}).get("oil_status", {}).get("status"),
            "overdue_reminders": [
                item for item in stats.get("reminders", []) if item.get("status") == "overdue"
            ],
        }


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: AutoManagerCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    known: set[int] = set()

    def _add() -> None:
        entities: list[BinarySensorEntity] = []
        for vehicle in (coordinator.data or {}).get("vehicles", []):
            vehicle_id = int(vehicle["id"])
            if vehicle_id in known:
                continue
            known.add(vehicle_id)
            entities.extend(
                AutoManagerVehicleBinarySensor(coordinator, vehicle, description)
                for description in VEHICLE_BINARY_SENSORS
            )
        if entities:
            async_add_entities(entities)

    _add()
    entry.async_on_unload(coordinator.async_add_listener(_add))
