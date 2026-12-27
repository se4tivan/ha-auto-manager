# Архитектура

## Обзор

Система разделена на два слоя:

1. **Backend (FastAPI + SQLAlchemy)** — источник истины: хранение данных, валидация, расчёты, экспорт, бэкап, аудит.
2. **Home Assistant custom integration** — тонкий клиент к REST API: coordinator опрашивает backend, создаёт сущности и вызывает сервисы.

Такое разделение устраняет дублирование бизнес-логики: расход топлива, cost/km, напоминания и финансовый журнал считаются только в backend.

## Компоненты

```text
Home Assistant (auto_manager integration)
        │  REST + X-API-Key / signed download token
        ▼
FastAPI app (backend/app)
  ├─ api/routes        — HTTP слой
  ├─ api/schemas       — Pydantic валидация/сериализация
  ├─ services/managers — бизнес-операции (CRUD + доменные правила)
  ├─ reports           — статистика, Excel, CSV
  ├─ core              — config, security, audit, backup, events
  └─ storage           — SQLAlchemy models + session
        │
        ▼
SQLite (по умолчанию) / PostgreSQL (через DATABASE_URL)
        │
        ├─ data/exports    — сгенерированные .xlsx/.csv (временные ссылки)
        ├─ data/backups    — zip-бэкапы + manifest
        └─ data/documents  — вложения
```

## Доменная модель

- `vehicles` — профиль автомобиля. Стартовые записи: два демо-автомобиля, только подтверждённые поля.
- `mileage_records` — показания одометра (ручные и созданные событиями топлива/ТО/ремонта).
- `fuel_records` — заправки; источник для расхода топлива.
- `oil_changes` — замены масла с интервалами.
- `maintenance_records` / `repair_records` + `service_items` — работы/ремонты и позиции.
- `maintenance_schedules` / `reminders` — плановые работы и статусы.
- `expense_records` — **единый финансовый журнал**.
- `attachments` — метаданные файлов.
- `settings` — ключ/значение (валюта, язык и т.п.).
- `audit_log` — before/after snapshot для изменений/удалений.

## Ключевые правила

### Деньги и числа
- Внутри: `Decimal`.
- В БД: `Numeric`.
- В API JSON: number (через Pydantic serializer), но парсинг идёт через `Decimal`.

### Пробег
- Новое значение не может быть меньше последнего подтверждённого, если не передан явный override.
- Исторические события не удаляются silently: удаление пишет audit.

### Топливо
- Full-tank интервал считается только между двумя `is_full_tank=true` записями.
- Литры интервала = сумма литров от предыдущего full tank до текущего включительно.
- Интервал ненадёжный при `missed_previous=true` или некорректной последовательности.
- `total_cost` вычисляется из `liters * price_per_liter`, если не задан явно; несогласованные значения отклоняются.

### Единый журнал расходов
- На каждую заправку/масло/ТО/ремонт создаётся/обновляется `expense_record` с `source_type/source_id`.
- Ручной expense нельзя привязать к конфликтующему source; автозапись нельзя редактировать как обычную без обновления источника.
- Unique constraint защищает от дублей.

### Безопасность
- API key проверяется dependency на `/api/v1/*` (кроме публичного health/metadata и signed downloads).
- Download endpoints принимают либо `X-API-Key`/Bearer, либо HMAC token (`?token=`), привязанный к имени файла/ресурсу.
- Вложения: whitelist расширений/MIME, лимит размера, нормализация имени, хранение вне произвольного пути, проверка `ensure_within`.
- Ошибки не раскрывают stack trace в production-режиме.

### Бэкапы
- `create_backup()` делает SQLite snapshot (`backup` API sqlite3), пакует DB + manifest в ZIP.
- Manifest хранит SHA-256 и размер файлов.
- `restore_backup(confirm=true)` проверяет manifest/hash, создаёт safety-copy текущей БД, заменяет DB атомарно через temp copy, пересоздаёт engine.

## Excel

`reports/excel_export.py` генерирует workbook через openpyxl:
- русские заголовки;
- `freeze_panes`, `auto_filter`;
- числовые форматы (`#,##0.0`, `#,##0.00`);
- строка «Итого»;
- графики (line/bar/pie в зависимости от листа);
- безопасный путь в `exports/` и имя с timestamp + random token.

## Home Assistant

- `config_flow.py` — ввод URL/API key, проверка `/health`.
- `coordinator.py` — периодический poll (`DataUpdateCoordinator`), нормализация ответов.
- `sensor.py` / `binary_sensor.py` / `button.py` — сущности на основе статистики backend.
- `__init__.py` — сервисы HA (`add_*`, `export_excel`, `create_backup`, `refresh`) и fire event.
- `diagnostics.py` — диагностика без секретов.

## Расширение

- Новая сущность: модель + schema + manager + route + тест + (опционально) HA sensor/service.
- Новый отчёт: добавить builder в `reports/` и endpoint.
- PostgreSQL: переключить `AUTO_MANAGER_DATABASE_URL`; Alembic уже настроен.
