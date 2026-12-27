"""Constants for the HA Auto Manager integration."""

from __future__ import annotations

from typing import Final

DOMAIN: Final = "auto_manager"
DEFAULT_NAME: Final = "HA Auto Manager"
DEFAULT_SCAN_INTERVAL: Final = 300
MIN_SCAN_INTERVAL: Final = 30

CONF_URL: Final = "url"
CONF_API_KEY: Final = "api_key"
CONF_SCAN_INTERVAL: Final = "scan_interval"
CONF_VERIFY_SSL: Final = "verify_ssl"

ATTR_VEHICLE_ID: Final = "vehicle_id"
ATTR_VEHICLE: Final = "vehicle"
ATTR_ODOMETER: Final = "odometer"
ATTR_EVENT_DATE: Final = "event_date"
ATTR_NOTE: Final = "note"
ATTR_LITERS: Final = "liters"
ATTR_PRICE_PER_LITER: Final = "price_per_liter"
ATTR_TOTAL_COST: Final = "total_cost"
ATTR_IS_FULL_TANK: Final = "is_full_tank"
ATTR_STATION_NAME: Final = "station_name"
ATTR_FUEL_TYPE: Final = "fuel_type"
ATTR_TITLE: Final = "title"
ATTR_CATEGORY: Final = "category"
ATTR_PARTS_COST: Final = "parts_cost"
ATTR_LABOR_COST: Final = "labor_cost"
ATTR_SERVICE_NAME: Final = "service_name"
ATTR_DESCRIPTION: Final = "description"
ATTR_AMOUNT: Final = "amount"
ATTR_PERIOD: Final = "period"
ATTR_OIL_COST: Final = "oil_cost"
ATTR_FILTER_COST: Final = "filter_cost"
ATTR_INTERVAL_KM: Final = "interval_km"
ATTR_INTERVAL_MONTHS: Final = "interval_months"
ATTR_BRAND: Final = "brand"
ATTR_OIL_NAME: Final = "oil_name"
ATTR_VISCOSITY: Final = "viscosity"
ATTR_VOLUME_L: Final = "volume_l"

SERVICE_ADD_MILEAGE: Final = "add_mileage"
SERVICE_ADD_REFUELING: Final = "add_refueling"
SERVICE_ADD_OIL_CHANGE: Final = "add_oil_change"
SERVICE_ADD_MAINTENANCE: Final = "add_maintenance"
SERVICE_ADD_REPAIR: Final = "add_repair"
SERVICE_ADD_EXPENSE: Final = "add_expense"
SERVICE_EXPORT_EXCEL: Final = "export_excel"
SERVICE_CREATE_BACKUP: Final = "create_backup"
SERVICE_REFRESH: Final = "refresh"

SERVICE_NAMES: Final = (
    SERVICE_ADD_MILEAGE,
    SERVICE_ADD_REFUELING,
    SERVICE_ADD_OIL_CHANGE,
    SERVICE_ADD_MAINTENANCE,
    SERVICE_ADD_REPAIR,
    SERVICE_ADD_EXPENSE,
    SERVICE_EXPORT_EXCEL,
    SERVICE_CREATE_BACKUP,
    SERVICE_REFRESH,
)

EVENT_REFUELING_ADDED: Final = "auto_manager_refueling_added"
EVENT_OIL_CHANGED: Final = "auto_manager_oil_changed"
EVENT_MAINTENANCE_ADDED: Final = "auto_manager_maintenance_added"
EVENT_REPAIR_ADDED: Final = "auto_manager_repair_added"
EVENT_MILEAGE_UPDATED: Final = "auto_manager_mileage_updated"
EVENT_MAINTENANCE_DUE: Final = "auto_manager_maintenance_due"
EVENT_EXPORT_COMPLETED: Final = "auto_manager_export_completed"
EVENT_BACKUP_COMPLETED: Final = "auto_manager_backup_completed"

PLATFORMS: Final = ["sensor", "binary_sensor", "button"]
