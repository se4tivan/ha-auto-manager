"""Diagnostics support for HA Auto Manager."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant

from .const import CONF_API_KEY, DOMAIN
from .coordinator import AutoManagerCoordinator


async def async_get_config_entry_diagnostics(
    hass: HomeAssistant, entry: ConfigEntry
) -> dict[str, Any]:
    coordinator: AutoManagerCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    data = coordinator.data or {}
    return {
        "config": {
            "url": entry.data.get("url"),
            "api_key_configured": bool(entry.data.get(CONF_API_KEY)),
            "scan_interval": entry.options.get("scan_interval", entry.data.get("scan_interval")),
            "verify_ssl": entry.data.get("verify_ssl", True),
        },
        "vehicles": [
            {
                "id": vehicle.get("id"),
                "name": vehicle.get("name"),
                "current_odometer": vehicle.get("current_odometer"),
                "is_active": vehicle.get("is_active"),
            }
            for vehicle in data.get("vehicles", [])
        ],
        "family_totals": data.get("family", {}).get("totals", {}),
        "reminders": data.get("reminders", []),
        "statistics_available_for": sorted(data.get("statistics", {})),
        "last_export": coordinator.last_export,
    }
