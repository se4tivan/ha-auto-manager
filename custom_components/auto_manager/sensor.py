"""Sensors for HA Auto Manager."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import AutoManagerCoordinator
from .entity import AutoManagerFamilyEntity, AutoManagerVehicleEntity


def _nested(data: dict[str, Any], *keys: str) -> Any:
    value: Any = data
    for key in keys:
        if not isinstance(value, dict):
            return None
        value = value.get(key)
    return value


@dataclass(frozen=True, kw_only=True)
class VehicleSensorDescription(SensorEntityDescription):
    """Sensor description for a vehicle value."""

    value_fn: Callable[[dict[str, Any]], Any]


VEHICLE_SENSORS: tuple[VehicleSensorDescription, ...] = (
    VehicleSensorDescription(
        key="odometer",
        translation_key="odometer",
        icon="mdi:counter",
        native_unit_of_measurement="km",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.TOTAL_INCREASING,
        value_fn=lambda s: _nested(s, "vehicle", "current_odometer"),
    ),
    VehicleSensorDescription(
        key="period_distance",
        translation_key="period_distance",
        icon="mdi:map-marker-distance",
        native_unit_of_measurement="km",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda s: _nested(s, "mileage", "period_distance"),
    ),
    VehicleSensorDescription(
        key="average_daily_km",
        translation_key="average_daily_km",
        icon="mdi:speedometer",
        native_unit_of_measurement="km/d",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda s: _nested(s, "mileage", "average_daily"),
    ),
    VehicleSensorDescription(
        key="fuel_consumption",
        translation_key="fuel_consumption",
        icon="mdi:fuel",
        native_unit_of_measurement="L/100km",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda s: _nested(s, "fuel", "average_consumption"),
    ),
    VehicleSensorDescription(
        key="last_fuel_consumption",
        translation_key="last_fuel_consumption",
        icon="mdi:fuel",
        native_unit_of_measurement="L/100km",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda s: _nested(s, "fuel", "last_consumption"),
    ),
    VehicleSensorDescription(
        key="fuel_liters",
        translation_key="fuel_liters",
        icon="mdi:gas-station",
        native_unit_of_measurement="L",
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda s: _nested(s, "fuel", "total_liters"),
    ),
    VehicleSensorDescription(
        key="fuel_cost",
        translation_key="fuel_cost",
        icon="mdi:cash",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda s: _nested(s, "fuel", "total_cost"),
    ),
    VehicleSensorDescription(
        key="refuelings",
        translation_key="refuelings",
        icon="mdi:gas-station-outline",
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda s: _nested(s, "fuel", "refuelings_count"),
    ),
    VehicleSensorDescription(
        key="cost_per_100km",
        translation_key="cost_per_100km",
        icon="mdi:cash-100",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda s: _nested(s, "fuel", "cost_per_100km"),
    ),
    VehicleSensorDescription(
        key="expenses_total",
        translation_key="expenses_total",
        icon="mdi:wallet",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda s: _nested(s, "expenses", "total"),
    ),
    VehicleSensorDescription(
        key="expenses_month",
        translation_key="expenses_month",
        icon="mdi:calendar-month",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda s: (
            _nested(s, "expenses", "by_month", date.today().strftime("%Y-%m")) or 0.0
        ),
    ),
    VehicleSensorDescription(
        key="cost_per_km",
        translation_key="cost_per_km",
        icon="mdi:cash",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda s: _nested(s, "expenses", "cost_per_km"),
    ),
    VehicleSensorDescription(
        key="maintenance_cost",
        translation_key="maintenance_cost",
        icon="mdi:wrench",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda s: _nested(s, "expenses", "by_category", "maintenance"),
    ),
    VehicleSensorDescription(
        key="repair_cost",
        translation_key="repair_cost",
        icon="mdi:car-wrench",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda s: _nested(s, "expenses", "by_category", "repair"),
    ),
    VehicleSensorDescription(
        key="oil_status",
        translation_key="oil_status",
        icon="mdi:oil",
        device_class=SensorDeviceClass.ENUM,
        options=["ok", "due_soon", "overdue", "no_data", "no_interval"],
        value_fn=lambda s: _nested(s, "maintenance", "oil_status", "status"),
    ),
    VehicleSensorDescription(
        key="oil_remaining_km",
        translation_key="oil_remaining_km",
        icon="mdi:road-variant",
        native_unit_of_measurement="km",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda s: _nested(s, "maintenance", "oil_status", "remaining_km"),
    ),
    VehicleSensorDescription(
        key="oil_remaining_days",
        translation_key="oil_remaining_days",
        icon="mdi:calendar-clock",
        native_unit_of_measurement="d",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda s: _nested(s, "maintenance", "oil_status", "remaining_days"),
    ),
    VehicleSensorDescription(
        key="oil_due_odometer",
        translation_key="oil_due_odometer",
        icon="mdi:counter",
        native_unit_of_measurement="km",
        value_fn=lambda s: _nested(s, "maintenance", "oil_status", "due_odometer"),
    ),
    VehicleSensorDescription(
        key="oil_due_date",
        translation_key="oil_due_date",
        icon="mdi:calendar",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda s: _nested(s, "maintenance", "oil_status", "due_date"),
    ),
    VehicleSensorDescription(
        key="last_oil_date",
        translation_key="last_oil_date",
        icon="mdi:oil",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda s: _nested(s, "maintenance", "last_oil_change", "date"),
    ),
    VehicleSensorDescription(
        key="last_refueling_date",
        translation_key="last_refueling_date",
        icon="mdi:gas-station",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda s: _nested(s, "last_refueling", "date"),
    ),
    VehicleSensorDescription(
        key="last_refueling_liters",
        translation_key="last_refueling_liters",
        icon="mdi:gas-station",
        native_unit_of_measurement="L",
        value_fn=lambda s: _nested(s, "last_refueling", "liters"),
    ),
    VehicleSensorDescription(
        key="last_odometer_date",
        translation_key="last_odometer_date",
        icon="mdi:calendar-check",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda s: _nested(s, "mileage", "last_reading_date"),
    ),
    VehicleSensorDescription(
        key="next_maintenance",
        translation_key="next_maintenance",
        icon="mdi:clipboard-check",
        value_fn=lambda s: _nested(s, "maintenance", "next_maintenance", "title"),
    ),
    VehicleSensorDescription(
        key="next_maintenance_km",
        translation_key="next_maintenance_km",
        icon="mdi:counter",
        native_unit_of_measurement="km",
        value_fn=lambda s: _nested(s, "maintenance", "next_maintenance", "remaining_km"),
    ),
    VehicleSensorDescription(
        key="next_maintenance_date",
        translation_key="next_maintenance_date",
        icon="mdi:calendar",
        device_class=SensorDeviceClass.DATE,
        value_fn=lambda s: _nested(s, "maintenance", "next_maintenance", "due_date"),
    ),
    VehicleSensorDescription(
        key="reminders_count",
        translation_key="reminders_count",
        icon="mdi:bell",
        value_fn=lambda s: len(s.get("reminders", [])),
    ),
)


@dataclass(frozen=True, kw_only=True)
class FamilySensorDescription(SensorEntityDescription):
    value_fn: Callable[[dict[str, Any]], Any]


FAMILY_SENSORS: tuple[FamilySensorDescription, ...] = (
    FamilySensorDescription(
        key="vehicles_count",
        translation_key="vehicles_count",
        icon="mdi:car-multiple",
        value_fn=lambda f: _nested(f, "totals", "vehicles_count"),
    ),
    FamilySensorDescription(
        key="total_mileage",
        translation_key="total_mileage",
        icon="mdi:counter",
        native_unit_of_measurement="km",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda f: _nested(f, "totals", "total_mileage"),
    ),
    FamilySensorDescription(
        key="total_expenses",
        translation_key="total_expenses",
        icon="mdi:wallet",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda f: _nested(f, "totals", "total_expenses"),
    ),
    FamilySensorDescription(
        key="fuel_cost",
        translation_key="fuel_cost",
        icon="mdi:fuel",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda f: _nested(f, "totals", "fuel_cost"),
    ),
    FamilySensorDescription(
        key="maintenance_cost",
        translation_key="maintenance_cost",
        icon="mdi:wrench",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda f: _nested(f, "totals", "maintenance_cost"),
    ),
    FamilySensorDescription(
        key="repair_cost",
        translation_key="repair_cost",
        icon="mdi:car-wrench",
        device_class=SensorDeviceClass.MONETARY,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda f: _nested(f, "totals", "repair_cost"),
    ),
    FamilySensorDescription(
        key="period_distance",
        translation_key="period_distance",
        icon="mdi:map-marker-distance",
        native_unit_of_measurement="km",
        device_class=SensorDeviceClass.DISTANCE,
        state_class=SensorStateClass.TOTAL,
        value_fn=lambda f: _nested(f, "totals", "period_distance"),
    ),
    FamilySensorDescription(
        key="expenses_count",
        translation_key="expenses_count",
        icon="mdi:format-list-numbered",
        value_fn=lambda f: _nested(f, "totals", "expenses_count"),
    ),
)


class AutoManagerVehicleSensor(AutoManagerVehicleEntity, SensorEntity):
    entity_description: VehicleSensorDescription

    def __init__(
        self,
        coordinator: AutoManagerCoordinator,
        vehicle: dict[str, Any],
        description: VehicleSensorDescription,
    ) -> None:
        super().__init__(coordinator, vehicle)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_vehicle_{self.vehicle_id}_{description.key}"

    @property
    def native_value(self) -> Any:
        raw = self.entity_description.value_fn(self.statistics)
        if raw is None:
            return None
        if isinstance(raw, float):
            return round(raw, 3)
        return raw

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self.entity_description.device_class == SensorDeviceClass.MONETARY:
            return str(
                self.statistics.get("expenses", {}).get("currency")
                or self.vehicle.get("currency")
                or "EUR"
            )
        return self.entity_description.native_unit_of_measurement

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        stats = self.statistics
        return {
            "vehicle_id": self.vehicle_id,
            "vehicle": self.vehicle.get("name"),
            "currency": stats.get("expenses", {}).get("currency", self.vehicle.get("currency")),
            "generated_at": stats.get("generated_at"),
        }


class AutoManagerFamilySensor(AutoManagerFamilyEntity, SensorEntity):
    entity_description: FamilySensorDescription

    def __init__(
        self,
        coordinator: AutoManagerCoordinator,
        description: FamilySensorDescription,
    ) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{DOMAIN}_family_{description.key}"

    @property
    def native_value(self) -> Any:
        raw = self.entity_description.value_fn(self.family)
        if raw is None:
            return None
        if isinstance(raw, float):
            return round(raw, 3)
        return raw

    @property
    def native_unit_of_measurement(self) -> str | None:
        if self.entity_description.device_class == SensorDeviceClass.MONETARY:
            return str(_nested(self.family, "totals", "currency") or "EUR")
        return self.entity_description.native_unit_of_measurement


async def async_setup_entry(
    hass: HomeAssistant, entry: ConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    coordinator: AutoManagerCoordinator = hass.data[DOMAIN][entry.entry_id]["coordinator"]
    known: set[int] = set()

    def _add() -> None:
        entities: list[SensorEntity] = []
        for vehicle in (coordinator.data or {}).get("vehicles", []):
            vehicle_id = int(vehicle["id"])
            if vehicle_id in known:
                continue
            known.add(vehicle_id)
            entities.extend(
                AutoManagerVehicleSensor(coordinator, vehicle, description)
                for description in VEHICLE_SENSORS
            )
        if entities:
            async_add_entities(entities)

    _add()
    async_add_entities(
        AutoManagerFamilySensor(coordinator, description) for description in FAMILY_SENSORS
    )
    entry.async_on_unload(coordinator.async_add_listener(_add))


__all__ = [
    "FAMILY_SENSORS",
    "VEHICLE_SENSORS",
    "AutoManagerFamilySensor",
    "AutoManagerVehicleSensor",
]
