"""Set up the HA Auto Manager integration and register services."""

from __future__ import annotations

import logging
from datetime import date
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import config_validation as cv

from .const import (
    ATTR_AMOUNT,
    ATTR_BRAND,
    ATTR_CATEGORY,
    ATTR_DESCRIPTION,
    ATTR_EVENT_DATE,
    ATTR_FILTER_COST,
    ATTR_FUEL_TYPE,
    ATTR_INTERVAL_KM,
    ATTR_INTERVAL_MONTHS,
    ATTR_IS_FULL_TANK,
    ATTR_LABOR_COST,
    ATTR_LITERS,
    ATTR_NOTE,
    ATTR_ODOMETER,
    ATTR_OIL_COST,
    ATTR_OIL_NAME,
    ATTR_PARTS_COST,
    ATTR_PERIOD,
    ATTR_PRICE_PER_LITER,
    ATTR_SERVICE_NAME,
    ATTR_STATION_NAME,
    ATTR_TITLE,
    ATTR_TOTAL_COST,
    ATTR_VEHICLE,
    ATTR_VEHICLE_ID,
    ATTR_VISCOSITY,
    ATTR_VOLUME_L,
    DOMAIN,
    EVENT_BACKUP_COMPLETED,
    EVENT_EXPORT_COMPLETED,
    EVENT_MAINTENANCE_ADDED,
    EVENT_MILEAGE_UPDATED,
    EVENT_OIL_CHANGED,
    EVENT_REFUELING_ADDED,
    EVENT_REPAIR_ADDED,
    PLATFORMS,
    SERVICE_ADD_EXPENSE,
    SERVICE_ADD_MAINTENANCE,
    SERVICE_ADD_MILEAGE,
    SERVICE_ADD_OIL_CHANGE,
    SERVICE_ADD_REFUELING,
    SERVICE_ADD_REPAIR,
    SERVICE_CREATE_BACKUP,
    SERVICE_EXPORT_EXCEL,
    SERVICE_REFRESH,
)
from .coordinator import AutoManagerApiError, AutoManagerCoordinator, create_api

_LOGGER = logging.getLogger(__name__)

VEHICLE_SELECTOR = {
    vol.Optional(ATTR_VEHICLE_ID): cv.positive_int,
    vol.Optional(ATTR_VEHICLE): cv.string,
}

DATE_FIELD = vol.Optional(ATTR_EVENT_DATE)

SERVICE_SCHEMAS: dict[str, vol.Schema] = {
    SERVICE_ADD_MILEAGE: vol.Schema(
        {
            **VEHICLE_SELECTOR,
            vol.Required(ATTR_ODOMETER): vol.Coerce(float),
            DATE_FIELD: cv.date,
            vol.Optional(ATTR_NOTE): cv.string,
        }
    ),
    SERVICE_ADD_REFUELING: vol.Schema(
        {
            **VEHICLE_SELECTOR,
            vol.Required(ATTR_ODOMETER): vol.Coerce(float),
            vol.Required(ATTR_LITERS): vol.All(vol.Coerce(float), vol.Range(min=0.001)),
            vol.Optional(ATTR_PRICE_PER_LITER): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_TOTAL_COST): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_IS_FULL_TANK, default=True): cv.boolean,
            vol.Optional(ATTR_STATION_NAME): cv.string,
            vol.Optional(ATTR_FUEL_TYPE): cv.string,
            DATE_FIELD: cv.date,
            vol.Optional(ATTR_NOTE): cv.string,
        }
    ),
    SERVICE_ADD_OIL_CHANGE: vol.Schema(
        {
            **VEHICLE_SELECTOR,
            vol.Required(ATTR_ODOMETER): vol.Coerce(float),
            vol.Optional(ATTR_OIL_COST, default=0): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_FILTER_COST, default=0): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_LABOR_COST, default=0): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_INTERVAL_KM): vol.All(vol.Coerce(int), vol.Range(min=1)),
            vol.Optional(ATTR_INTERVAL_MONTHS): vol.All(vol.Coerce(int), vol.Range(min=1)),
            vol.Optional(ATTR_BRAND): cv.string,
            vol.Optional(ATTR_OIL_NAME): cv.string,
            vol.Optional(ATTR_VISCOSITY): cv.string,
            vol.Optional(ATTR_VOLUME_L): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_SERVICE_NAME): cv.string,
            DATE_FIELD: cv.date,
            vol.Optional(ATTR_NOTE): cv.string,
        }
    ),
    SERVICE_ADD_MAINTENANCE: vol.Schema(
        {
            **VEHICLE_SELECTOR,
            vol.Required(ATTR_TITLE): cv.string,
            vol.Required(ATTR_ODOMETER): vol.Coerce(float),
            vol.Optional(ATTR_CATEGORY): cv.string,
            vol.Optional(ATTR_PARTS_COST, default=0): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_LABOR_COST, default=0): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_SERVICE_NAME): cv.string,
            DATE_FIELD: cv.date,
            vol.Optional(ATTR_NOTE): cv.string,
        }
    ),
    SERVICE_ADD_REPAIR: vol.Schema(
        {
            **VEHICLE_SELECTOR,
            vol.Required(ATTR_TITLE): cv.string,
            vol.Required(ATTR_ODOMETER): vol.Coerce(float),
            vol.Optional(ATTR_CATEGORY): cv.string,
            vol.Optional(ATTR_DESCRIPTION): cv.string,
            vol.Optional(ATTR_PARTS_COST, default=0): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_LABOR_COST, default=0): vol.All(vol.Coerce(float), vol.Range(min=0)),
            vol.Optional(ATTR_SERVICE_NAME): cv.string,
            DATE_FIELD: cv.date,
            vol.Optional(ATTR_NOTE): cv.string,
        }
    ),
    SERVICE_ADD_EXPENSE: vol.Schema(
        {
            **VEHICLE_SELECTOR,
            vol.Required(ATTR_AMOUNT): vol.All(vol.Coerce(float), vol.Range(min=0.01)),
            vol.Required(ATTR_CATEGORY): cv.string,
            vol.Optional(ATTR_DESCRIPTION): cv.string,
            vol.Optional(ATTR_ODOMETER): vol.Coerce(float),
            DATE_FIELD: cv.date,
            vol.Optional(ATTR_NOTE): cv.string,
        }
    ),
    SERVICE_EXPORT_EXCEL: vol.Schema(
        {
            vol.Optional(ATTR_VEHICLE_ID): cv.positive_int,
            vol.Optional(ATTR_PERIOD, default="all"): cv.string,
        }
    ),
    SERVICE_CREATE_BACKUP: vol.Schema({}),
    SERVICE_REFRESH: vol.Schema({}),
}


def _coordinators(hass: HomeAssistant) -> list[AutoManagerCoordinator]:
    return [
        item["coordinator"]
        for item in hass.data.get(DOMAIN, {}).values()
        if isinstance(item, dict) and "coordinator" in item
    ]


def _resolve(hass: HomeAssistant, data: dict[str, Any]) -> tuple[AutoManagerCoordinator, int]:
    last_error: Exception | None = None
    for coordinator in _coordinators(hass):
        try:
            return coordinator, coordinator.resolve_vehicle(data)
        except ValueError as err:
            last_error = err
    raise HomeAssistantError(str(last_error or "Интеграция Auto Manager не настроена"))


def _iso_date(data: dict[str, Any]) -> str | None:
    value = data.get(ATTR_EVENT_DATE)
    if value is None:
        return date.today().isoformat()
    return value.isoformat() if isinstance(value, date) else str(value)


def _payload(data: dict[str, Any], keys: tuple[str, ...]) -> dict[str, Any]:
    result = {key: data[key] for key in keys if key in data and data[key] is not None}
    return result


async def _call(
    coordinator: AutoManagerCoordinator,
    path: str,
    payload: dict[str, Any],
    event: str,
    vehicle_id: int,
) -> Any:
    try:
        return await coordinator.async_add_record(path, payload, event, vehicle_id)
    except AutoManagerApiError as err:
        raise HomeAssistantError(f"Auto Manager: {err.message}") from err


async def _handle_mileage(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    coordinator, vehicle_id = _resolve(hass, call.data)
    payload = _payload(call.data, (ATTR_ODOMETER, ATTR_NOTE))
    payload[ATTR_EVENT_DATE] = _iso_date(call.data)
    result = await _call(
        coordinator,
        f"/api/v1/vehicles/{vehicle_id}/mileage",
        payload,
        EVENT_MILEAGE_UPDATED,
        vehicle_id,
    )
    return {"vehicle_id": vehicle_id, "record": result}


async def _handle_refueling(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    coordinator, vehicle_id = _resolve(hass, call.data)
    payload = _payload(
        call.data,
        (
            ATTR_ODOMETER,
            ATTR_LITERS,
            ATTR_PRICE_PER_LITER,
            ATTR_TOTAL_COST,
            ATTR_IS_FULL_TANK,
            ATTR_STATION_NAME,
            ATTR_FUEL_TYPE,
            ATTR_NOTE,
        ),
    )
    payload[ATTR_EVENT_DATE] = _iso_date(call.data)
    result = await _call(
        coordinator,
        f"/api/v1/vehicles/{vehicle_id}/fuel",
        payload,
        EVENT_REFUELING_ADDED,
        vehicle_id,
    )
    return {"vehicle_id": vehicle_id, "record": result}


async def _handle_oil(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    coordinator, vehicle_id = _resolve(hass, call.data)
    payload = _payload(
        call.data,
        (
            ATTR_ODOMETER,
            ATTR_OIL_COST,
            ATTR_FILTER_COST,
            ATTR_LABOR_COST,
            ATTR_INTERVAL_KM,
            ATTR_INTERVAL_MONTHS,
            ATTR_BRAND,
            ATTR_OIL_NAME,
            ATTR_VISCOSITY,
            ATTR_VOLUME_L,
            ATTR_SERVICE_NAME,
            ATTR_NOTE,
        ),
    )
    payload[ATTR_EVENT_DATE] = _iso_date(call.data)
    result = await _call(
        coordinator, f"/api/v1/vehicles/{vehicle_id}/oil", payload, EVENT_OIL_CHANGED, vehicle_id
    )
    return {"vehicle_id": vehicle_id, "record": result}


async def _handle_maintenance(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    coordinator, vehicle_id = _resolve(hass, call.data)
    payload = _payload(
        call.data,
        (
            ATTR_TITLE,
            ATTR_ODOMETER,
            ATTR_CATEGORY,
            ATTR_PARTS_COST,
            ATTR_LABOR_COST,
            ATTR_SERVICE_NAME,
            ATTR_NOTE,
        ),
    )
    payload[ATTR_EVENT_DATE] = _iso_date(call.data)
    result = await _call(
        coordinator,
        f"/api/v1/vehicles/{vehicle_id}/maintenance",
        payload,
        EVENT_MAINTENANCE_ADDED,
        vehicle_id,
    )
    return {"vehicle_id": vehicle_id, "record": result}


async def _handle_repair(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    coordinator, vehicle_id = _resolve(hass, call.data)
    payload = _payload(
        call.data,
        (
            ATTR_TITLE,
            ATTR_ODOMETER,
            ATTR_CATEGORY,
            ATTR_DESCRIPTION,
            ATTR_PARTS_COST,
            ATTR_LABOR_COST,
            ATTR_SERVICE_NAME,
            ATTR_NOTE,
        ),
    )
    payload[ATTR_EVENT_DATE] = _iso_date(call.data)
    result = await _call(
        coordinator,
        f"/api/v1/vehicles/{vehicle_id}/repairs",
        payload,
        EVENT_REPAIR_ADDED,
        vehicle_id,
    )
    return {"vehicle_id": vehicle_id, "record": result}


async def _handle_expense(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    coordinator, vehicle_id = _resolve(hass, call.data)
    payload = _payload(
        call.data, (ATTR_AMOUNT, ATTR_CATEGORY, ATTR_DESCRIPTION, ATTR_ODOMETER, ATTR_NOTE)
    )
    payload[ATTR_EVENT_DATE] = _iso_date(call.data)
    result = await _call(
        coordinator,
        f"/api/v1/vehicles/{vehicle_id}/expenses",
        payload,
        "auto_manager_expense_added",
        vehicle_id,
    )
    return {"vehicle_id": vehicle_id, "record": result}


async def _handle_export(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    coordinators = _coordinators(hass)
    if not coordinators:
        raise HomeAssistantError("Интеграция Auto Manager не настроена")
    coordinator = coordinators[0]
    payload: dict[str, Any] = {ATTR_PERIOD: call.data.get(ATTR_PERIOD, "all")}
    vehicle_id = call.data.get(ATTR_VEHICLE_ID)
    if vehicle_id is not None:
        payload[ATTR_VEHICLE_ID] = int(vehicle_id)
    try:
        result = await coordinator.api.post("/api/v1/reports/excel", json=payload)
    except AutoManagerApiError as err:
        raise HomeAssistantError(f"Auto Manager: {err.message}") from err
    base = coordinator.api.base_url.rstrip("/")
    result["download_url"] = f"{base}{result['download_url']}"
    coordinator.last_export = result
    hass.bus.async_fire(EVENT_EXPORT_COMPLETED, result)
    return result


async def _handle_backup(hass: HomeAssistant, call: ServiceCall) -> dict[str, Any]:
    coordinators = _coordinators(hass)
    if not coordinators:
        raise HomeAssistantError("Интеграция Auto Manager не настроена")
    coordinator = coordinators[0]
    try:
        result = await coordinator.api.post("/api/v1/backup")
    except AutoManagerApiError as err:
        raise HomeAssistantError(f"Auto Manager: {err.message}") from err
    base = coordinator.api.base_url.rstrip("/")
    result["download_url"] = f"{base}{result['download_url']}"
    hass.bus.async_fire(EVENT_BACKUP_COMPLETED, result)
    return result


async def _handle_refresh(hass: HomeAssistant, call: ServiceCall) -> None:
    for coordinator in _coordinators(hass):
        await coordinator.async_request_refresh()


HANDLERS = {
    SERVICE_ADD_MILEAGE: _handle_mileage,
    SERVICE_ADD_REFUELING: _handle_refueling,
    SERVICE_ADD_OIL_CHANGE: _handle_oil,
    SERVICE_ADD_MAINTENANCE: _handle_maintenance,
    SERVICE_ADD_REPAIR: _handle_repair,
    SERVICE_ADD_EXPENSE: _handle_expense,
    SERVICE_EXPORT_EXCEL: _handle_export,
    SERVICE_CREATE_BACKUP: _handle_backup,
    SERVICE_REFRESH: _handle_refresh,
}


async def async_setup(hass: HomeAssistant, config: dict[str, Any]) -> bool:
    """Register domain services exactly once."""
    hass.data.setdefault(DOMAIN, {})
    if hass.data[DOMAIN].get("_services_registered"):
        return True

    async def _make_handler(name: str):
        async def _handler(call: ServiceCall) -> dict[str, Any] | None:
            return await HANDLERS[name](hass, call)

        return _handler

    for name, schema in SERVICE_SCHEMAS.items():
        hass.services.async_register(
            DOMAIN,
            name,
            await _make_handler(name),
            schema=schema,
            supports_response=SupportsResponse.OPTIONAL,
        )
    hass.data[DOMAIN]["_services_registered"] = True
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    api = create_api(hass, entry)
    coordinator = AutoManagerCoordinator(hass, entry, api)
    await coordinator.async_config_entry_first_refresh()
    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {"coordinator": coordinator}
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    return True


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    unloaded = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unloaded:
        hass.data.get(DOMAIN, {}).pop(entry.entry_id, None)
    return unloaded
