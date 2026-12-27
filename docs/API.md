# API

Base URL: `http://<host>:8650/api/v1`

Аутентификация (если задан `AUTO_MANAGER_API_KEY`):
- `X-API-Key: <key>` или `Authorization: Bearer <key>`.
- Для download-ссылок Excel/backup/document используется signed `?token=` (генерируется сервером), либо те же заголовки.

## Health / meta

### `GET /api/v1/health`
Публичный healthcheck.

```json
{
  "status": "ok",
  "version": "1.0.0",
  "database": "ok",
  "vehicles": 2,
  "auth_enabled": true,
  "time": "2026-12-04T00:00:00Z"
}
```

### `GET /api/v1/meta/options`
Справочники для UI (категории расходов, типы событий, соответствие `event_categories` тип события → категория расхода, типы топлива, периоды, интервалы ТО).

## Vehicles

- `GET /api/v1/vehicles?include_inactive=false&limit&offset`
- `POST /api/v1/vehicles`
- `GET /api/v1/vehicles/{vehicle_id}` — профиль + агрегированная статистика
- `PATCH /api/v1/vehicles/{vehicle_id}`
- `DELETE /api/v1/vehicles/{vehicle_id}` — soft delete (`is_active=false`, запись в audit)

Профиль автомобиля поддерживает `tank_capacity` (объём бака) и `fuel_type` (рекомендуемое топливо). Эти поля возвращаются в `/vehicles`, `/vehicles/{id}`, `/vehicles/{id}/statistics` и `/family/statistics`.

Пример создания (обычно не нужно — демо-автомобили уже созданы):

```json
{
  "name": "Demo Car 3 (2022)",
  "initial_odometer": 100000,
  "currency": "EUR",
  "tank_capacity": 50,
  "fuel_type": "АИ95"
}
```

## Mileage

- `GET /api/v1/vehicles/{id}/mileage?from_date=&to_date=`
- `POST /api/v1/vehicles/{id}/mileage`
- `PATCH /api/v1/vehicles/{id}/mileage/{record_id}`
- `DELETE /api/v1/vehicles/{id}/mileage/{record_id}`
- `GET /api/v1/vehicles/{id}/mileage/statistics?period=month|year|all|custom&from_date=&to_date=`

Пример:

```json
{
  "event_date": "2026-12-01",
  "odometer": 152340,
  "note": "после поездки",
  "source": "manual",
  "allow_decrease": false
}
```

## Fuel

- `GET /api/v1/vehicles/{id}/fuel`
- `POST /api/v1/vehicles/{id}/fuel`
- `PATCH /api/v1/vehicles/{id}/fuel/{record_id}`
- `DELETE /api/v1/vehicles/{id}/fuel/{record_id}`
- `GET /api/v1/vehicles/{id}/fuel/statistics?period=all`

```json
{
  "event_date": "2026-12-01",
  "odometer": 152500,
  "liters": 42.3,
  "price_per_liter": 1.679,
  "total_cost": 71.02,
  "is_full_tank": true,
  "missed_previous": false,
  "station_name": "Neste",
  "note": "95 E10"
}
```

`total_cost` можно не передавать — будет рассчитан как `liters * price_per_liter`.

## Oil / Maintenance / Repairs / Schedules

- `GET/POST/PATCH/DELETE /api/v1/vehicles/{id}/oil`
- `GET /api/v1/vehicles/{id}/oil/status`
- `GET/POST/PATCH/DELETE /api/v1/vehicles/{id}/maintenance`
- `GET/POST/PATCH/DELETE /api/v1/vehicles/{id}/repairs`
- `GET/POST/PATCH/DELETE /api/v1/vehicles/{id}/schedules`
- `GET /api/v1/vehicles/{id}/reminders?include_ok=true`

Maintenance/repair поддерживают `items[]` (позиции работ/запчастей).

## Expenses

- `GET /api/v1/vehicles/{id}/expenses`
- `POST /api/v1/vehicles/{id}/expenses`
- `PATCH /api/v1/expenses/{expense_id}`
- `DELETE /api/v1/expenses/{expense_id}`
- `GET /api/v1/expenses/summary?vehicle_id=&period=`

Категории: `fuel`, `oil`, `maintenance`, `repair`, `insurance`, `tax`, `parking`, `toll`, `wash`, `tires`, `other`.

Записи с `source_type != manual` (созданные заправкой/ТО/ремонтом) защищены от ручного редактирования/удаления через обычный expense endpoint.

## Family / statistics

- `GET /api/v1/family/statistics?period=`
- `GET /api/v1/family/overview`
- `GET /api/v1/family/expenses?period=`
- `GET /api/v1/family/comparison?period=`
- `GET /api/v1/family/reminders?include_soon=true`
- `POST /api/v1/family/reminders/sync`

## Reports

### `POST /api/v1/reports/excel`
```json
{"vehicle_id": 1, "period": "all"}
```
`vehicle_id=null` или отсутствие — семейный отчёт.

Ответ:
```json
{
  "filename": "Demo_Car_1__2020_20261204_120000_abcd1234ef56.xlsx",
  "download_url": "/api/v1/reports/download/Demo_Car_1__2020_...xlsx?token=...",
  "expires_at": "2026-12-05T12:00:00Z",
  "size_bytes": 12345,
  "sheets": ["Vehicle Info", "Mileage", "Fuel", "Oil Changes", "Maintenance", "Repairs", "Expenses", "Reminders", "Statistics"]
}
```

### `GET /api/v1/reports/download/{filename}?token=...`
Скачивание Excel. Разрешено по signed token или API key.

### `GET /api/v1/reports/csv?entity=mileage&vehicle_id=1`
`entity`: `vehicles|mileage|fuel|oil|maintenance|repairs|expenses`.

## Backup

- `POST /api/v1/backup` — создать ZIP backup.
- `GET /api/v1/backup` — список.
- `POST /api/v1/backup/verify/{filename}` — проверить manifest + SHA-256.
- `GET /api/v1/backup/download/{filename}?token=...`
- `POST /api/v1/backup/restore`:

```json
{"filename": "auto_manager_backup_20261204_120000.zip", "confirm": true}
```

Без `confirm=true` restore вернёт ошибку валидации.

## Documents

- `POST /api/v1/documents/upload` (multipart): `file`, `vehicle_id`, `event_type`, `event_id?`, `note?`
- `GET /api/v1/documents?vehicle_id=&event_type=&event_id=`
- `GET /api/v1/documents/{id}/download?token=...`
- `DELETE /api/v1/documents/{id}`

Ограничения: размер до `AUTO_MANAGER_MAX_UPLOAD_MB`, разрешённые расширения: `.jpg .jpeg .png .webp .heic .pdf .csv .txt`.

## Audit

- `GET /api/v1/audit?entity=&entity_id=&limit=&offset=`

Возвращает действия `create/update/delete/deactivate/restore` с before/after snapshot.
