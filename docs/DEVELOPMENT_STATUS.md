# DEVELOPMENT_STATUS

## Текущее состояние

**Статус:** MVP реализован, базовые проверки пройдены.  
**Дата обновления:** 2026-12-04 (локальная среда).

Команды ниже выполняются из корня репозитория `ha-auto-manager`.

## Что сделано

### 1. Backend / данные
- FastAPI + SQLAlchemy 2.x + Pydantic 2.x, структура `backend/app/*`.
- SQLite по умолчанию, PostgreSQL через `AUTO_MANAGER_DATABASE_URL`.
- ORM-модели: vehicles, mileage_records, fuel_records, oil_changes, maintenance_records, repair_records, service_items, maintenance_schedules, reminders, expense_records, attachments, settings, audit_log.
- Стартовые автомобили создаются при `init_db()`: **Demo Car 1 (2020)**, **Demo Car 2 (2021)**.
- Стартовые данные не содержат выдуманных VIN/номеров/ТТХ; `current_odometer` стартует с 0.

### 2. Бизнес-логика
- Пробег: CRUD, проверка монотонности, `allow_decrease` только явно, пересчёт текущего одометра.
- Заправки: full/partial, расчёт total/price, full-to-full интервалы, missed_previous, ненадёжные интервалы помечаются.
- Масло/ТО/ремонты: CRUD, позиции работ, напоминания по km/дате, статусы OK/soon/overdue.
- Единый журнал расходов: автозаписи из fuel/oil/maintenance/repair + ручные расходы, защита от дублей (`source_type+source_id`), запрет ручного редактирования автозаписей.
- Статистика: по авто и семье, cost/km, cost/100km, month breakdown, сравнение.

### 3. Отчёты / файлы
- Excel (`openpyxl`): отчёт по авто и Family Auto Report, русские листы, freeze panes, автофильтр, итоги, графики, безопасное имя файла.
- CSV экспорт по сущностям.
- Download ссылки безопасные; при включённом API key используется HMAC signed token (`?token=`), также принимается `X-API-Key`/Bearer.
- Вложения: проверка расширения/MIME/размера, безопасное имя, хранение в `data/documents`, защита от path traversal.

### 4. Backup / безопасность
- Backup ZIP: DB snapshot + manifest SHA-256 + documents.
- Verify backup, restore только с `confirm=true`, safety-copy перед restore.
- API key auth (опционально), audit log для create/update/delete.
- CORS настраивается env.

### 5. UI / HA / DevOps
- Встроенный web UI: `/ui` (dashboard/add/expenses/reports/settings/vehicle tabs).
- Home Assistant custom integration `auto_manager`: config/option flow, coordinator, sensors, binary sensors, button, services, diagnostics, translations ru/en.
- Lovelace dashboard YAML + README.
- Dockerfile/docker-compose, `.env.example`, scripts install/uninstall/run.
- Alembic инициализирован, создана миграция `be4f37eb1ba8_initial_schema.py`.

## Проверки (выполнено)

Выполнено в корне проекта (кроме отмеченных):

```bash
cd backend && ../.venv/bin/python -m compileall -q app
# OK

.venv/bin/ruff check .
# All checks passed!

.venv/bin/ruff format --check .
# 96 files already formatted

cd backend && ../.venv/bin/mypy app
# Success: no issues found in 61 source files

.venv/bin/pytest -q
# 57 passed

.venv/bin/pytest --cov=app --cov-report=term-missing -q
# 57 passed, TOTAL coverage 82%
```

Дополнительно:
- `alembic upgrade head` выполнялся на чистой БД (smoke-проверка миграции) — успешно.
- Ручной smoke через FastAPI TestClient: health/vehicles/mileage/fuel/oil/maintenance/expenses/export/backup — OK.
- Тестовые артефакты `backend/data/test_smoke.db*` удалены.

## Ограничения / риски

- SQLite — режим по умолчанию; PostgreSQL поддержан конфигом, но реальная нагрузочная/интеграционная проверка с Postgres не выполнялась.
- Покрытие 82% суммарно; есть менее покрытые модули (часть route-веток/CLI/events/некоторые manager delete/update ветки).
- HA интеграция проверена статическими тестами структуры/контрактов и ручной проверкой кода; реальный запуск внутри Home Assistant в этой сессии не выполнялся (HA config не изменялся).
- PDF-карточка как отдельный артефакт не генерируется (есть Excel/CSV/UI).
- Для HTTPS-страницы HA встроенный iframe на HTTP backend будет блокироваться браузером (нужен HTTPS/reverse proxy).

## Следующие шаги (если продолжать)

1. Прогнать интеграцию в живом Home Assistant (devcontainer/тестовый инстанс) и проверить services/events/entity registry.
2. Добавить API-тесты на delete/update ветки fuel/maintenance/repair и restore edge-cases (поднять coverage > 85-90%).
3. GitHub Actions CI настроен (`.github/workflows/ci.yml`): ruff, mypy, pytest.
4. При необходимости — optional Postgres compose профиль и CI job.
5. Добавить импорт исторических данных из CSV/Excel (маппинг колонок).
6. Добавить печатную PDF/PWA-версию карточки обслуживания.
