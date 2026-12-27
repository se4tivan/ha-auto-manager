"""Base entities for HA Auto Manager."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import AutoManagerCoordinator


class AutoManagerVehicleEntity(CoordinatorEntity[AutoManagerCoordinator]):
    """Entity bound to a single vehicle device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: AutoManagerCoordinator, vehicle: dict[str, Any]) -> None:
        super().__init__(coordinator)
        self.vehicle_id = int(vehicle["id"])
        self._vehicle = vehicle
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, f"vehicle_{self.vehicle_id}")},
            name=vehicle.get("name") or f"Автомобиль {self.vehicle_id}",
            manufacturer=vehicle.get("make"),
            model=vehicle.get("model"),
            serial_number=vehicle.get("vin") or None,
            configuration_url=f"{coordinator.api.base_url}/ui",
        )

    @property
    def vehicle(self) -> dict[str, Any]:
        return self._vehicle

    @property
    def statistics(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get("statistics", {}).get(self.vehicle_id, {})

    @property
    def available(self) -> bool:
        return super().available and self.vehicle_id in (
            (self.coordinator.data or {}).get("statistics", {})
        )


class AutoManagerFamilyEntity(CoordinatorEntity[AutoManagerCoordinator]):
    """Entity bound to the shared family device."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: AutoManagerCoordinator) -> None:
        super().__init__(coordinator)
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, "family")},
            name="Семейный автопарк",
            manufacturer="HA Auto Manager",
            model="Family overview",
            configuration_url=f"{coordinator.api.base_url}/ui",
        )

    @property
    def family(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get("family", {})

    @property
    def totals(self) -> dict[str, Any]:
        return self.family.get("totals", {})
