# Интеграция Home Assistant

## Что делает интеграция

`custom_components/auto_manager` подключается к backend по HTTP и предоставляет:

- config flow (UI-настройка URL + API key);
- DataUpdateCoordinator (poll);
- sensors (пробег, расход, стоимость, масло и т.д.);
- binary sensors (просрочено масло/ТО);
- button (refresh/export/backup);
- services (добавление записей, экспорт, backup, refresh);
- diagnostics (без секретов).

Интеграция **не считает** расход/деньги сама — она отображает данные backend.

## Установка

### Автоматически (рекомендуется)

```bash
./scripts/install.sh /path/to/homeassistant/config
```

Скрипт:
- создаёт `custom_components/` при необходимости;
- если `auto_manager` уже есть — переносит в `auto_manager.backup.<timestamp>`;
- копирует новую версию;
- не редактирует `configuration.yaml` и не перезапускает HA.

Опционально скопировать dashboard файлы в `www`:

```bash
./scripts/install.sh /path/to/homeassistant/config --with-dashboard
```

### Вручную

Скопировать папку `custom_components/auto_manager` в `<HA_CONFIG>/custom_components/auto_manager`.

## Настройка в UI

1. Перезапустите Home Assistant.
2. Settings → Devices & Services → Add Integration.
3. Найдите **HA Auto Manager**.
4. Введите:
   - **Backend URL**: `http://192.168.x.x:8650` (или ваш адрес)
   - **API key**: значение `AUTO_MANAGER_API_KEY` (если задано)

Config flow проверяет `/api/v1/health`.

## Сущности

Для каждого автомобиля создаются sensors/binary_sensors (примерный набор):

- `sensor.<car>_odometer`
- `sensor.<car>_average_fuel_consumption`
- `sensor.<car>_last_fuel_consumption`
- `sensor.<car>_fuel_cost_month`
- `sensor.<car>_total_cost_month`
- `sensor.<car>_cost_per_km`
- `sensor.<car>_last_refueling`
- `sensor.<car>_last_service`
- `sensor.<car>_days_since_oil_change`
- `sensor.<car>_km_since_oil_change`
- `sensor.<car>_next_oil_change`
- `binary_sensor.<car>_oil_change_due`
- `binary_sensor.<car>_maintenance_due`

Семейные сущности:
- `sensor.family_total_expenses_month`
- `sensor.family_fuel_expenses_month`
- `sensor.family_maintenance_expenses_month`
- кнопки refresh/export/backup.

Точные `entity_id` зависят от registry HA; смотрите Developer Tools → States.

## Сервисы

Домен: `auto_manager`

- `add_mileage` — `{vehicle|vehicle_id, odometer, date?, note?}`
- `add_refueling` — `{vehicle|vehicle_id, odometer, liters, total_cost?, price_per_liter?, ...}`
- `add_oil_change`
- `add_maintenance`
- `add_repair`
- `add_expense`
- `export_excel` — `{vehicle_id?}`
- `create_backup`
- `refresh`

Пример automation:

```yaml
automation:
  - alias: Auto Manager - напоминание о масле
    trigger:
      - platform: event
        event_type: auto_manager_maintenance_due
    action:
      - service: notify.mobile_app_phone
        data:
          title: "Авто: обслуживание"
          message: >-
            {{ trigger.event.data.vehicle_name }}: {{ trigger.event.data.title }}
            ({{ trigger.event.data.status }})
```

## События

- `auto_manager_refueling_added`
- `auto_manager_oil_changed`
- `auto_manager_maintenance_added`
- `auto_manager_repair_added`
- `auto_manager_mileage_updated`
- `auto_manager_maintenance_due`
- `auto_manager_export_completed`
- `auto_manager_backup_completed`
- `auto_manager_expense_added`

## Dashboard

См. `dashboard/README.md`. Самый простой путь — Raw configuration editor.

Важно: если HA открыт по HTTPS, iframe на HTTP backend будет заблокирован браузером. Решение: reverse proxy/HTTPS для backend или доступ по HTTP в локальной сети.

## Удаление

```bash
./scripts/uninstall.sh /path/to/homeassistant/config
```

Скрипт переносит интеграцию в backup-папку, **не удаляя** данные backend (`backend/data`).
