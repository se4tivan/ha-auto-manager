"""Domain constants and human readable labels.

Codes are stored in the database; Russian labels are the default UI language.
"""

from __future__ import annotations

from typing import Final

EVENT_TYPE_LABELS: Final[dict[str, str]] = {
    "refueling": "Заправка",
    "oil_change": "Замена масла",
    "oil_filter": "Замена масляного фильтра",
    "air_filter": "Замена воздушного фильтра",
    "cabin_filter": "Замена салонного фильтра",
    "spark_plugs": "Замена свечей",
    "brake_pads": "Замена тормозных колодок",
    "brake_discs": "Замена тормозных дисков",
    "tires": "Замена шин",
    "tire_service": "Шиномонтаж",
    "engine_repair": "Ремонт двигателя",
    "transmission_repair": "Ремонт коробки передач",
    "suspension_repair": "Ремонт подвески",
    "brake_repair": "Ремонт тормозной системы",
    "electrical_repair": "Ремонт электрики",
    "battery": "Замена аккумулятора",
    "maintenance": "Техническое обслуживание",
    "insurance": "Страховка",
    "tax": "Налог",
    "inspection": "Техосмотр",
    "wash": "Мойка",
    "parking": "Парковка",
    "tolls": "Платные дороги",
    "parts": "Покупка запчастей",
    "other_expense": "Другие расходы",
    "other": "Другое событие",
}

EVENT_TYPES: Final[tuple[str, ...]] = tuple(EVENT_TYPE_LABELS)

#: Fuel grades offered by the built-in web UI. ``fuel_type`` is free text in
#: the database, so older or custom values keep working.
FUEL_TYPES: Final[tuple[str, ...]] = ("АИ92", "АИ95", "АИ95+", "АИ100", "ДТ")

EXPENSE_CATEGORY_LABELS: Final[dict[str, str]] = {
    "fuel": "Топливо",
    "oil": "Масло",
    "filters": "Фильтры",
    "parts": "Запчасти",
    "repair": "Ремонт",
    "maintenance": "Техническое обслуживание",
    "insurance": "Страховка",
    "tax": "Налог",
    "inspection": "Техосмотр",
    "tires": "Шины",
    "tire_service": "Шиномонтаж",
    "wash": "Мойка",
    "parking": "Парковка",
    "tolls": "Платные дороги",
    "battery": "Аккумулятор",
    "other": "Прочие расходы",
}

EXPENSE_CATEGORIES: Final[tuple[str, ...]] = tuple(EXPENSE_CATEGORY_LABELS)

#: Ready-made maintenance intervals offered by the "Интервалы ТО" form.
#: Each preset becomes a plan in ``maintenance_schedules`` (km and/or months).
#: ``interval_km`` / ``interval_months`` are only sensible defaults shown in the
#: form; the user can change or clear them. ``group`` is used for the form layout.
MAINTENANCE_PRESETS: Final[tuple[dict[str, object], ...]] = (
    # --- Двигатель ---
    {
        "code": "engine_oil",
        "group": "Двигатель",
        "title": "Масло двигателя (ДВС)",
        "category": "oil",
        "interval_km": 5000,
        "interval_months": 12,
    },
    {
        "code": "oil_filter",
        "group": "Двигатель",
        "title": "Масляный фильтр",
        "category": "filters",
        "interval_km": 5000,
        "interval_months": 12,
    },
    {
        "code": "air_filter",
        "group": "Двигатель",
        "title": "Воздушный фильтр",
        "category": "filters",
        "interval_km": 5000,
        "interval_months": 12,
    },
    {
        "code": "cabin_filter",
        "group": "Двигатель",
        "title": "Салонный фильтр",
        "category": "filters",
        "interval_km": 15000,
        "interval_months": 12,
    },
    {
        "code": "fuel_filter",
        "group": "Двигатель",
        "title": "Топливный фильтр",
        "category": "filters",
        "interval_km": 30000,
        "interval_months": 24,
    },
    {
        "code": "spark_plugs",
        "group": "Двигатель",
        "title": "Свечи зажигания",
        "category": "parts",
        "interval_km": 30000,
        "interval_months": 36,
    },
    {
        "code": "timing_belt",
        "group": "Двигатель",
        "title": "Ремень / цепь ГРМ",
        "category": "maintenance",
        "interval_km": 90000,
        "interval_months": 84,
    },
    {
        "code": "accessory_belt",
        "group": "Двигатель",
        "title": "Ремень навесного оборудования",
        "category": "maintenance",
        "interval_km": 60000,
        "interval_months": 60,
    },
    # --- Коробка передач ---
    {
        "code": "atf_at",
        "group": "Коробка передач",
        "title": "Масло АКПП (AT)",
        "category": "oil",
        "interval_km": 60000,
        "interval_months": 48,
    },
    {
        "code": "mtf_mt",
        "group": "Коробка передач",
        "title": "Масло МКПП (MT)",
        "category": "oil",
        "interval_km": 60000,
        "interval_months": 60,
    },
    {
        "code": "cvt_fluid",
        "group": "Коробка передач",
        "title": "Масло CVT",
        "category": "oil",
        "interval_km": 60000,
        "interval_months": 48,
    },
    {
        "code": "amt_fluid",
        "group": "Коробка передач",
        "title": "Масло АМТ (AMT)",
        "category": "oil",
        "interval_km": 60000,
        "interval_months": 48,
    },
    {
        "code": "differential_fluid",
        "group": "Коробка передач",
        "title": "Масло редуктора / дифференциала",
        "category": "oil",
        "interval_km": 60000,
        "interval_months": 48,
    },
    # --- Тормозная система ---
    {
        "code": "brake_pads_front",
        "group": "Тормозная система",
        "title": "Тормозные колодки передние",
        "category": "parts",
        "interval_km": 30000,
        "interval_months": 24,
    },
    {
        "code": "brake_pads_rear",
        "group": "Тормозная система",
        "title": "Тормозные колодки задние",
        "category": "parts",
        "interval_km": 40000,
        "interval_months": 36,
    },
    {
        "code": "brake_discs",
        "group": "Тормозная система",
        "title": "Тормозные диски",
        "category": "parts",
        "interval_km": 60000,
        "interval_months": 60,
    },
    {
        "code": "brake_fluid",
        "group": "Тормозная система",
        "title": "Тормозная жидкость",
        "category": "maintenance",
        "interval_km": 40000,
        "interval_months": 24,
    },
    # --- Охлаждение и жидкости ---
    {
        "code": "coolant",
        "group": "Охлаждение и жидкости",
        "title": "Антифриз",
        "category": "maintenance",
        "interval_km": 60000,
        "interval_months": 60,
    },
    {
        "code": "power_steering_fluid",
        "group": "Охлаждение и жидкости",
        "title": "Жидкость ГУР",
        "category": "maintenance",
        "interval_km": 60000,
        "interval_months": 48,
    },
    {
        "code": "battery",
        "group": "Охлаждение и жидкости",
        "title": "Аккумулятор",
        "category": "battery",
        "interval_km": 60000,
        "interval_months": 60,
    },
    # --- Подвеска и шины ---
    {
        "code": "suspension",
        "group": "Подвеска и шины",
        "title": "Амортизаторы / подвеска",
        "category": "parts",
        "interval_km": 80000,
        "interval_months": 96,
    },
    {
        "code": "tires",
        "group": "Подвеска и шины",
        "title": "Шины",
        "category": "tires",
        "interval_km": 60000,
        "interval_months": 60,
    },
    # --- Документы и платежи ---
    {
        "code": "insurance",
        "group": "Документы и платежи",
        "title": "Страховка (ОСАГО/КАСКО)",
        "category": "insurance",
        "interval_km": None,
        "interval_months": 12,
    },
    {
        "code": "inspection",
        "group": "Документы и платежи",
        "title": "Техосмотр",
        "category": "inspection",
        "interval_km": None,
        "interval_months": 12,
    },
    {
        "code": "tax",
        "group": "Документы и платежи",
        "title": "Транспортный налог",
        "category": "tax",
        "interval_km": None,
        "interval_months": 12,
    },
)

#: Maps a non-fuel event type to its default expense category.
EVENT_TO_CATEGORY: Final[dict[str, str]] = {
    "refueling": "fuel",
    "oil_change": "oil",
    "oil_filter": "filters",
    "air_filter": "filters",
    "cabin_filter": "filters",
    "spark_plugs": "parts",
    "brake_pads": "parts",
    "brake_discs": "parts",
    "tires": "tires",
    "tire_service": "tire_service",
    "engine_repair": "repair",
    "transmission_repair": "repair",
    "suspension_repair": "repair",
    "brake_repair": "repair",
    "electrical_repair": "repair",
    "battery": "battery",
    "maintenance": "maintenance",
    "insurance": "insurance",
    "tax": "tax",
    "inspection": "inspection",
    "wash": "wash",
    "parking": "parking",
    "tolls": "tolls",
    "parts": "parts",
    "other_expense": "other",
    "other": "other",
}

OIL_INTERVAL_EVENT_TYPES: Final[frozenset[str]] = frozenset(
    {"oil_change", "oil_filter", "air_filter", "cabin_filter", "spark_plugs"}
)

SOON_STATUS: Final[str] = "due_soon"
OVERDUE_STATUS: Final[str] = "overdue"
OK_STATUS: Final[str] = "ok"

DEFAULT_SETTINGS: Final[dict[str, str]] = {
    "currency": "EUR",
    "language": "ru",
    "distance_unit": "km",
    "fuel_unit": "L",
    "consumption_unit": "L/100km",
    "timezone": "Europe/Berlin",
}
