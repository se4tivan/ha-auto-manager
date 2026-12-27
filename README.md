# HA Auto Manager

`HA Auto Manager` — рабочий автомобильный журнал для двух и более автомобилей семьи с бэкендом, SQLite/PostgreSQL-хранилищем, Excel-экспортом и интеграцией Home Assistant.

Проект закрывает практический кейс: вести пробег, заправки, масло, ТО, ремонты и прочие расходы в одной системе, видеть расход топлива и стоимость владения, выгружать отчёты и использовать данные в Home Assistant.

## Что реализовано

- **Автомобили**: стартовые профили `Demo Car 1 (2020)` (бак 50 л, АИ95) и `Demo Car 2 (2021)` (бак 45 л, АИ92); объём бака и рекомендуемое топливо можно указать при добавлении автомобиля и видеть на дашборде и в карточке.
- **Пробег**: история показаний, валидация монотонности, защита от случайного уменьшения (только с явным подтверждением), пересчёт `current_odometer`.
- **Заправки**: полный бак / неполный бак, расчёт стоимости, средняя цена за литр, расход `л/100 км` по интервалам full-to-full, отметка ненадёжных интервалов (`missed_previous`).
- **Масло / ТО / ремонты**: отдельные сущности, позиции работ/запчастей, напоминания по пробегу и/или дате, статусы `OK / Скоро / Просрочено`.
- **Единый финансовый журнал**: таблица `expense_records` — ручные расходы + автозаписи из топлива/масла/ТО/ремонтов без двойного учёта (`source_type + source_id`, unique).
- **Отчёты**: статистика по авто и по семье, сравнение автомобилей, CSV, Excel (`.xlsx`) с русскими листами, автофильтрами, закреплением заголовков, итогами и графиками.
- **Документы**: вложения к событиям (фото/PDF/чеки) с проверкой размера/MIME/расширения, безопасным именем и защитой от path traversal.
- **Бэкап/restore**: ZIP с `auto_manager.db`, `manifest.json` (SHA-256), проверка целостности, restore только после `confirm=true`, safety-copy перед восстановлением.
- **Безопасность**: опциональный API key (`X-API-Key` / Bearer), signed download token для Excel/backup/document links, аудит create/update/delete.
- **UI**: встроенный веб-интерфейс на FastAPI (`/ui`) + Lovelace dashboard c iframe и нативными HA-сущностями. Через «Добавить запись» создаются все типы событий: пробег, заправка, масло, обслуживание, ремонт и любые расходы (мойка, парковка, платные дороги, страховка, налог и др.) — для расходов категория подставляется по типу события, достаточно указать дату и сумму; записи попадают в единый журнал и учитываются в статистике и семейных отчётах. Вкладка «Все траты» в карточке автомобиля показывает все расходы с датой, типом события, одометром (для заправок, масла, ТО и ремонтов) и суммой. Записи пробега, заправок, обслуживания, ремонтов и ручных расходов можно редактировать и удалять; тип топлива выбирается из списка `АИ92 / АИ95 / АИ95+ / АИ100 / ДТ`. Во вкладке «Регламент» задаются интервалы ТО по пробегу и/или месяцам (масло, фильтры, страховка, подвеска и т. п.) с расчётом следующего срока и напоминаниями. Готовый список работ (масло ДВС, AT/MT/CVT/AMT, фильтры, колодки, антифриз, тормозная жидкость, подвеска, страховка и др.) заполняется на отдельной странице «Интервалы ТО» — кнопка в «Настройках»; для масла ДВС, масляного и воздушного фильтров по умолчанию предложен интервал 5000 км.
- **Home Assistant**: custom integration `auto_manager` (config flow, coordinator, sensors, binary sensors, button, services, diagnostics, ru/en).

## Журнал изменений

Все изменения фиксируются в [`CHANGELOG.md`](CHANGELOG.md). После любого изменения кода, интерфейса, API, конфигурации или документации добавьте туда запись: что изменено и зачем.

## Структура проекта

```text
.
├── backend/
│   ├── app/                    # FastAPI + бизнес-логика
│   │   ├── api/                # REST routes + Pydantic schemas
│   │   ├── core/               # config/security/audit/backup/events
│   │   ├── expenses/           # единый журнал расходов
│   │   ├── fuel/               # заправки и расчёт расхода
│   │   ├── maintenance/        # масло, ТО, ремонты, напоминания
│   │   ├── mileage/            # пробег
│   │   ├── reports/            # статистика, Excel, CSV
│   │   ├── storage/            # SQLAlchemy models/database
│   │   └── static/index.html   # встроенный web UI
│   ├── migrations/             # Alembic
│   └── tests/                  # pytest
├── custom_components/auto_manager/  # Home Assistant integration
├── dashboard/                  # Lovelace YAML + инструкция
├── docker/                     # Dockerfile + docker-compose
├── docs/                       # документация
├── scripts/                    # install/uninstall/run scripts
├── CHANGELOG.md                # журнал изменений
├── AGENTS.md                   # правила ведения проекта и changelog
└── pyproject.toml
```

## Быстрый старт (локально)

Требования: Python 3.12+.

```bash
python3.12 -m venv .venv
.venv/bin/pip install -U pip
.venv/bin/pip install -e '.[dev]'
cp .env.example .env
# отредактируйте .env, минимум задайте AUTO_MANAGER_API_KEY
```

Запуск:

```bash
cd backend
../.venv/bin/python -m app.cli serve --host 127.0.0.1 --port 8650
```

Или через скрипт:

```bash
./scripts/run_backend.sh
```

После запуска:

- UI: `http://127.0.0.1:8650/ui`
- Health: `http://127.0.0.1:8650/api/v1/health`
- Swagger: `http://127.0.0.1:8650/api/docs`

## Переменные окружения

Основные параметры (см. `.env.example`):

| Переменная | Назначение | По умолчанию |
|---|---|---|
| `AUTO_MANAGER_API_KEY` | API-ключ. Пусто = auth отключён (только для локальной отладки) | пусто |
| `AUTO_MANAGER_DATABASE_URL` | SQLAlchemy URL | `sqlite:///./data/auto_manager.db` |
| `AUTO_MANAGER_HOST` / `AUTO_MANAGER_PORT` | bind backend | `127.0.0.1:8650` |
| `AUTO_MANAGER_DATA_DIR` | база/данные | `./data` |
| `AUTO_MANAGER_EXPORT_DIR` | Excel/CSV артефакты | `./data/exports` |
| `AUTO_MANAGER_BACKUP_DIR` | резервные копии | `./data/backups` |
| `AUTO_MANAGER_DOCUMENTS_DIR` | вложения | `./data/documents` |
| `AUTO_MANAGER_MAX_UPLOAD_MB` | лимит вложения | `10` |
| `AUTO_MANAGER_CORS_ORIGINS` | разрешённые origins для браузера | localhost/homeassistant |
| `AUTO_MANAGER_AUTO_BACKUP_HOURS` | авто-бэкап (0 = выкл.) | `0` |

## Docker

```bash
cd docker
cp ../.env.example ../.env   # задайте AUTO_MANAGER_API_KEY
docker compose --env-file ../.env up -d --build
```

Данные сохраняются в `../backend/data` (volume).

## Home Assistant

1. Скопировать интеграцию:

```bash
./scripts/install.sh /path/to/homeassistant/config
```

2. Перезапустить Home Assistant.
3. **Settings → Devices & Services → Add Integration → HA Auto Manager**.
4. Указать URL backend (например `http://homeassistant.local:8650`) и API key.
5. Импортировать dashboard из `dashboard/auto_manager_dashboard.yaml` (см. `dashboard/README.md`).

Интеграция не делает прямых записей в БД: все действия идут через REST API backend.

## API (основное)

| Метод | Путь | Назначение |
|---|---|---|
| GET | `/api/v1/health` | здоровье сервиса |
| GET/POST/PATCH/DELETE | `/api/v1/vehicles...` | автомобили |
| GET/POST/PATCH | `/api/v1/vehicles/{id}/mileage` | пробег |
| GET/POST/PATCH | `/api/v1/vehicles/{id}/fuel` | заправки |
| GET/POST/PATCH | `/api/v1/vehicles/{id}/oil` | замена масла |
| GET/POST/PATCH | `/api/v1/vehicles/{id}/maintenance` | ТО |
| GET/POST/PATCH | `/api/v1/vehicles/{id}/repairs` | ремонты |
| GET/POST/PATCH/DELETE | `/api/v1/expenses...` | расходы |
| GET | `/api/v1/family/*` | сводка/сравнение/напоминания |
| POST | `/api/v1/reports/excel` | генерация Excel |
| GET | `/api/v1/reports/csv` | CSV |
| POST/GET | `/api/v1/backup*` | бэкап/verify/download/restore |
| POST/GET/DELETE | `/api/v1/documents*` | вложения |
| GET | `/api/v1/audit` | аудит |

Полная спецификация: `docs/API.md` и Swagger `/api/docs`.

## Excel-отчёты

- `Demo_Car_1__2020_<timestamp>.xlsx` / `Demo_Car_2__2021_<timestamp>.xlsx` — по автомобилю.
- `Family_Auto_Report_<timestamp>.xlsx` — семейный отчёт.
- Листы: Vehicle Info, Mileage, Fuel, Oil Changes, Maintenance, Repairs, Expenses, Reminders, Statistics (+ Comparison/Overview для семьи).
- Форматирование: русские заголовки, freeze panes, автофильтр, ширины колонок, форматы дат/денег/литров, итоги, графики (пробег/расход/расходы по месяцам/категориям).

## Тесты и качество

Запуск из корня проекта:

```bash
.venv/bin/ruff check .
.venv/bin/ruff format --check .
cd backend && ../.venv/bin/python -m compileall -q app
cd backend && ../.venv/bin/mypy app
cd backend && ../.venv/bin/pytest -q
cd backend && ../.venv/bin/pytest --cov=app --cov-report=term-missing -q
```

Фактически проверено в этой среде (см. `DEVELOPMENT_STATUS.md`): compileall, ruff, ruff format, mypy, pytest `57 passed`, coverage `82%`.

## Ограничения / честные заметки

- По умолчанию SQLite; PostgreSQL поддерживается URL-ом, но production-миграции/нагрузка не прогонялись в этой среде.
- Автоматическая генерация PDF «красивой карточки» не реализована (есть Excel/CSV и печатаемый web UI).
- Расход топлива «точный» только для интервалов full-to-full; неполные заправки помечаются как менее надёжные.
- HA-интеграция рассчитана на локальный доступ к backend; для доступа из браузера по HTTPS нужен HTTPS/reverse-proxy и для backend (иначе iframe блокируется mixed content).
- Внешние зависимости (PyPI) должны быть доступны при установке.

## Документация

- `docs/ARCHITECTURE.md`
- `docs/API.md`
- `docs/INSTALL.md`
- `docs/HOME_ASSISTANT.md`
- `docs/BACKUP.md`
- `docs/DEVELOPMENT_STATUS.md`
