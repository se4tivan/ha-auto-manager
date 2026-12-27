"""Buttons for HA Auto Manager."""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.button import ButtonEntity, ButtonEntityDescription
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, EVENT_BACKUP_COMPLETED, EVENT_EXPORT_COMPLETED
from .coordinator import AutoManagerCoordinator
from .entity import AutoManagerFamilyEntity, AutoManagerVehicleEntity


@dataclass(frozen=True, kw_only=True)
class FamilyButtonDescription(ButtonEntityDescription):
    press_fn: Callable[[AutoManagerCoordinator], Awaitable[Any]]


async def _export_family(coordinator: AutoManagerCoordinator) -> Any:
    result = await coordinator.api.post("/api/v1/reports/excel", json={"period": "all"})
    result["download_url"] = f"{coordinator.api.base_url.rstrip('/')}{result['download_url']}"
    coordinator.last_export = result
    coordinator.hass.bus.async_fire(EVENT_EXPORT_COMPLETED, result)
    return result


async def _export_vehicle(coordinator: AutoManagerCoordinator, vehicle_id: int) -> Any:
    result = await coordinator.api.post(
        "/api/v1/reports/excel", json={"vehicle_id": vehicle_id, "period": "all"}
    )
    result["download_url"] = f"{coordinator.api.base_url.rstrip('/')}{result['download_url']}"
    coordinator.last_export = result
    coordinator.hass.bus.async_fire(EVENT_EXPORT_COMPLETED, result)
    return result


async def _backup(coordinator: AutoManagerCoordinator) -> Any:
    result = await coordinator.api.post("/api/v1/backup")
    result["download_url"] = f"{coordinator.api.base_url.rstrip('/')}{result['download_url']}"
    coordinator.hass.bus.async_fire(EVENT_BACKUP_COMPLETED, result)
    return result


async def _refresh(coordinator: AutoManagerCoordinator) -> None:
    await coordinator.async_request_refresh()


FAMILY_BUTTONS: tuple[FamilyButtonDescription, ...] = (
    FamilyButtonDescription(
        key="export_family_excel",
        translation_key="export_family_excel",
        icon="mdi:file-excel",
        press_fn=_export_family,
    ),
    FamilyButtonDescription(
        key="create_backup",
        translation_key="create_backup",
        icon="mdi:backup-restore",
        press_fn=_backup,
    ),
    FamilyButtonDescription(
        key="refresh",
        translation_key="refresh",
        icon="mdi:refresh",
        press_fn=_refresh,
    ),
)


class AutoManagerFamilyButton(AutoManagerFamilyEntity, ButtonEntity):
    entity_description: FamilyButtonDescription

    def __init__(
        self, coordinator: AutoManagerCoordinator, description: FamilyButtonDescription
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_family_{description.key}"

    async def async_press(self) -> None:
        await self.entity_description.press_fn(self.coordinator)


class AutoManagerVehicleExportButton(AutoManagerVehicleEntity, ButtonEntity):
    _attr_translation_key = "export_vehicle_excel"
    _attr_icon = "mdi:file-excel"

    def __init__(self, coordinator: AutoManagerCoordinator, vehicle: dict[str, Any]) -> None:
        super().__init__(coordinator, vehicle)
        self._attr_unique_id = f"{DOMAIN}_vehicle_{self.vehicle_id}_export_excel"

    async def async_press(self) -> None:
        await _export_vehicle(self.coordinator, self.vehicle_id)


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: AutoManagerCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    async_add_entities(
        AutoManagerFamilyButton(coordinator, description) for description in FAMILY_BUTTONS
    )
    known: set[int] = set()

    def _add() -> None:
        entities: list[ButtonEntity] = []
        for vehicle in (coordinator.data or {}).get("vehicles", []):
            vehicle_id = int(vehicle["id"])
            if vehicle_id in known:
                continue
            known.add(vehicle_id)
            entities.append(AutoManagerVehicleExportButton(coordinator, vehicle))
        if entities:
            async_add_entities(entities)

    _add()
    entry.async_on_unload(coordinator.async_add_listener(_add))
