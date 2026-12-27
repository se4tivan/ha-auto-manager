"""Data update coordinator for HA Auto Manager."""

from __future__ import annotations

import asyncio
import logging
from datetime import date, timedelta
from typing import Any

import aiohttp
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .const import (
    ATTR_EVENT_DATE,
    CONF_API_KEY,
    CONF_SCAN_INTERVAL,
    CONF_URL,
    CONF_VERIFY_SSL,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    EVENT_MAINTENANCE_DUE,
)

_LOGGER = logging.getLogger(__name__)


class AutoManagerApiError(Exception):
    """Raised when the backend returns an error."""

    def __init__(self, status: int, message: str) -> None:
        super().__init__(message)
        self.status = status
        self.message = message


class AutoManagerApi:
    """Small async client for the Auto Manager REST API."""

    def __init__(
        self, session: aiohttp.ClientSession, url: str, api_key: str, verify_ssl: bool
    ) -> None:
        self._session = session
        self._url = url.rstrip("/")
        self._api_key = api_key
        self._verify_ssl = verify_ssl

    @property
    def base_url(self) -> str:
        return self._url

    def _headers(self) -> dict[str, str]:
        if not self._api_key:
            return {}
        return {"X-API-Key": self._api_key}

    async def request(self, method: str, path: str, **kwargs: Any) -> Any:
        url = f"{self._url}{path}"
        try:
            async with self._session.request(
                method,
                url,
                headers=self._headers(),
                ssl=None if self._verify_ssl else False,
                **kwargs,
            ) as response:
                if response.status == 401:
                    raise ConfigEntryAuthFailed("Неверный API-ключ Auto Manager")
                if response.status >= 400:
                    text = await response.text()
                    raise AutoManagerApiError(response.status, text[:300])
                if response.content_type == "application/json":
                    return await response.json()
                return await response.read()
        except aiohttp.ClientError as err:
            raise AutoManagerApiError(0, f"Ошибка соединения: {err}") from err

    async def get(self, path: str, **kwargs: Any) -> Any:
        return await self.request("GET", path, **kwargs)

    async def post(self, path: str, **kwargs: Any) -> Any:
        return await self.request("POST", path, **kwargs)

    async def patch(self, path: str, **kwargs: Any) -> Any:
        return await self.request("PATCH", path, **kwargs)

    async def delete(self, path: str, **kwargs: Any) -> Any:
        return await self.request("DELETE", path, **kwargs)


class AutoManagerCoordinator(DataUpdateCoordinator[dict[str, Any]]):
    """Fetch vehicles, statistics and reminders from the backend."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: AutoManagerApi,
    ) -> None:
        interval = int(
            entry.options.get(
                CONF_SCAN_INTERVAL, entry.data.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
            )
        )
        super().__init__(
            hass,
            _LOGGER,
            name=DOMAIN,
            update_interval=timedelta(seconds=interval),
        )
        self.entry = entry
        self.api = api
        self.last_export: dict[str, Any] | None = None
        self._notified: set[tuple[int, str, str]] = set()

    @property
    def vehicle_ids(self) -> list[int]:
        return [vehicle["id"] for vehicle in (self.data or {}).get("vehicles", [])]

    async def _async_update_data(self) -> dict[str, Any]:
        try:
            vehicles_payload = await self.api.get(
                "/api/v1/vehicles", params={"include_inactive": "false"}
            )
            vehicles = vehicles_payload.get("items", [])
            stats = await asyncio.gather(
                *(
                    self.api.get(
                        f"/api/v1/vehicles/{vehicle['id']}/statistics", params={"period": "all"}
                    )
                    for vehicle in vehicles
                ),
                return_exceptions=True,
            )
        except ConfigEntryAuthFailed:
            raise
        except AutoManagerApiError as err:
            raise UpdateFailed(err.message) from err

        statistics: dict[int, dict[str, Any]] = {}
        for vehicle, result in zip(vehicles, stats, strict=False):
            if isinstance(result, Exception):
                _LOGGER.warning("Не удалось получить статистику %s: %s", vehicle["name"], result)
                continue
            statistics[vehicle["id"]] = result

        family: dict[str, Any] = {}
        reminders: list[dict[str, Any]] = []
        overview: dict[str, Any] = {}
        try:
            family = await self.api.get("/api/v1/family/statistics", params={"period": "all"})
            reminders = await self.api.get(
                "/api/v1/family/reminders", params={"include_soon": "true"}
            )
            overview = await self.api.get("/api/v1/family/overview")
        except AutoManagerApiError as err:
            _LOGGER.warning("Не удалось получить семейную статистику: %s", err.message)

        data = {
            "vehicles": vehicles,
            "statistics": statistics,
            "family": family,
            "reminders": reminders,
            "overview": overview,
        }
        self._fire_due_events(vehicles, reminders)
        return data

    def _fire_due_events(
        self, vehicles: list[dict[str, Any]], reminders: list[dict[str, Any]]
    ) -> None:
        names = {vehicle["id"]: vehicle["name"] for vehicle in vehicles}
        current = {
            (item.get("vehicle_id"), item.get("title"), item.get("status"))
            for item in reminders
            if item.get("status") in {"overdue", "due_soon"}
        }
        for vehicle_id, title, status in current - self._notified:
            self.hass.bus.async_fire(
                EVENT_MAINTENANCE_DUE,
                {
                    "vehicle_id": vehicle_id,
                    "vehicle": names.get(vehicle_id),
                    "title": title,
                    "status": status,
                    "reminder": next(
                        (
                            item
                            for item in reminders
                            if item.get("vehicle_id") == vehicle_id and item.get("title") == title
                        ),
                        None,
                    ),
                },
            )
        self._notified = current

    async def async_add_record(
        self, path: str, payload: dict[str, Any], event: str, vehicle_id: int
    ) -> Any:
        body = dict(payload)
        body.setdefault(ATTR_EVENT_DATE, date.today().isoformat())
        result = await self.api.post(path, json=body)
        await self.async_request_refresh()
        self.hass.bus.async_fire(
            event,
            {"vehicle_id": vehicle_id, "vehicle": self.vehicle_name(vehicle_id), "record": result},
        )
        return result

    def vehicle_name(self, vehicle_id: int) -> str | None:
        for vehicle in (self.data or {}).get("vehicles", []):
            if vehicle["id"] == vehicle_id:
                return vehicle["name"]
        return None

    def resolve_vehicle(self, data: dict[str, Any]) -> int:
        """Resolve a vehicle id from ``vehicle_id`` or a (partial) name."""

        raw_id = data.get("vehicle_id")
        if raw_id is not None:
            return int(raw_id)
        name = str(data.get("vehicle") or "").strip().casefold()
        if not name:
            raise ValueError("Укажите vehicle_id или название автомобиля")
        for vehicle in (self.data or {}).get("vehicles", []):
            if str(vehicle["name"]).casefold() == name:
                return int(vehicle["id"])
        for vehicle in (self.data or {}).get("vehicles", []):
            if name in str(vehicle["name"]).casefold():
                return int(vehicle["id"])
        raise ValueError(f"Автомобиль «{data.get('vehicle')}» не найден")


def create_api(hass: HomeAssistant, entry: ConfigEntry) -> AutoManagerApi:
    return AutoManagerApi(
        async_get_clientsession(hass),
        entry.data[CONF_URL],
        entry.data.get(CONF_API_KEY, ""),
        bool(entry.data.get(CONF_VERIFY_SSL, True)),
    )
