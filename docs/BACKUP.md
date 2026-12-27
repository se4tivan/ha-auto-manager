# Резервное копирование и восстановление

## Что входит в бэкап

`POST /api/v1/backup` создаёт ZIP-файл в `data/backups/`:

```text
auto_manager_backup_YYYYMMDD_HHMMSS.zip
├── auto_manager.db      # консистентный snapshot SQLite
├── manifest.json        # версия, время, SHA-256 и размеры файлов
└── documents/           # вложения (если есть)
```

Для SQLite используется `sqlite3.Connection.backup()` — это безопасный snapshot даже при работающем приложении.

## Создание бэкапа

### Через UI
Страница **Excel / Backup** → кнопка **Создать backup**.

### Через API

```bash
curl -X POST http://127.0.0.1:8650/api/v1/backup \
  -H "X-API-Key: $AUTO_MANAGER_API_KEY"
```

Ответ содержит `filename`, `download_url`, `sha256`, `size_bytes`.

### Через Home Assistant
Сервис `auto_manager.create_backup` или кнопка **Create backup**.

## Проверка целостности

```bash
curl -X POST "http://127.0.0.1:8650/api/v1/backup/verify/auto_manager_backup_YYYYMMDD_HHMMSS.zip" \
  -H "X-API-Key: $AUTO_MANAGER_API_KEY"
```

Проверяется:
- наличие `manifest.json`;
- наличие всех файлов из manifest;
- совпадение SHA-256 и размера для каждого файла.

Повреждённый/подменённый архив вернёт ошибку валидации.

## Скачивание

Ссылка `download_url` содержит signed token (если включён API key), поэтому её можно открыть из UI/HA. Для CLI используйте заголовок:

```bash
curl -L "http://127.0.0.1:8650/api/v1/backup/download/<filename>" \
  -H "X-API-Key: $AUTO_MANAGER_API_KEY" \
  -o backup.zip
```

## Восстановление

> Восстановление перезаписывает текущую SQLite-базу. Перед заменой автоматически создаётся safety-copy: `data/backups/before_restore_<timestamp>.db`.

### Через API

```bash
curl -X POST http://127.0.0.1:8650/api/v1/backup/restore \
  -H "X-API-Key: $AUTO_MANAGER_API_KEY" \
  -H "Content-Type: application/json" \
  -d '{"filename":"auto_manager_backup_YYYYMMDD_HHMMSS.zip","confirm":true}'
```

Без `"confirm": true` запрос будет отклонён.

### Что делает restore

1. Проверяет имя файла (защита от path traversal).
2. Проверяет manifest и SHA-256.
3. Создаёт safety-copy текущей `auto_manager.db`.
4. Распаковывает DB во временный файл.
5. Переключает SQLAlchemy engine, заменяет DB-файл.
6. Восстанавливает `documents/` из архива (если присутствуют).
7. Запускает `init_db()` (безопасно для существующей схемы).

## Автоматические бэкапы

В `.env`:

```env
AUTO_MANAGER_AUTO_BACKUP_HOURS=24
AUTO_MANAGER_BACKUP_KEEP=14
```

- `0` — авто-бэкап выключен.
- `AUTO_MANAGER_BACKUP_KEEP` — сколько последних backup-файлов хранить (старые удаляются после успешного создания).

Планировщик запускается в lifespan FastAPI.

## Рекомендации

- Храните копии `data/backups/` вне хоста (NAS/облако/внешний диск).
- Перед обновлением версии делайте ручной backup.
- Периодически выполняйте `verify`.
- Не храните `.env` с API key в публичном репозитории.
