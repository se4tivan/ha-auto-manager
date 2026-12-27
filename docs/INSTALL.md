# Установка

## Требования

- Linux/macOS/Windows (WSL)
- Python 3.12+
- Для Docker-варианта: Docker + Docker Compose

## Вариант A — локальный запуск

```bash
git clone <your-repo-url> ha-auto-manager
cd ha-auto-manager

python3.12 -m venv .venv
.venv/bin/pip install -U pip
.venv/bin/pip install -e '.[dev]'

cp .env.example .env
```

Отредактируйте `.env`:

```env
AUTO_MANAGER_API_KEY=<сгенерируйте_длинный_случайный_ключ>
AUTO_MANAGER_HOST=127.0.0.1
AUTO_MANAGER_PORT=8650
AUTO_MANAGER_DATABASE_URL=sqlite:///./data/auto_manager.db
```

Сгенерировать ключ:

```bash
python -c "import secrets; print(secrets.token_urlsafe(32))"
```

Запуск:

```bash
cd backend
../.venv/bin/python -m app.cli serve --host 127.0.0.1 --port 8650
```

Проверка:

```bash
curl http://127.0.0.1:8650/api/v1/health
```

## Вариант B — Docker

```bash
cp .env.example .env
# задайте AUTO_MANAGER_API_KEY
cd docker
docker compose --env-file ../.env up -d --build
```

Логи:

```bash
docker compose logs -f
```

Остановка:

```bash
docker compose down
```

Данные остаются в `backend/data/` (см. volume в compose).

## Вариант C — systemd (пример)

`/etc/systemd/system/ha-auto-manager.service`:

```ini
[Unit]
Description=HA Auto Manager backend
After=network.target

[Service]
Type=simple
WorkingDirectory=/opt/ha-auto-manager/backend
EnvironmentFile=/opt/ha-auto-manager/.env
ExecStart=/opt/ha-auto-manager/.venv/bin/python -m app.cli serve --host 0.0.0.0 --port 8650
Restart=on-failure
User=ha-auto-manager
Group=ha-auto-manager

[Install]
WantedBy=multi-user.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now ha-auto-manager
```

## Миграции

Приложение создаёт таблицы автоматически при старте (`init_db`). Для ручного управления Alembic:

```bash
cd backend
../.venv/bin/alembic upgrade head
```

Текущая миграция: `be4f37eb1ba8_initial_schema.py`.

## Первый запуск

При первом старте создаются:
- 2 демо-автомобиля: Demo Car 1 (2020), Demo Car 2 (2021) — без выдуманных VIN/номеров/ТТХ;
- настройки по умолчанию (`base_currency=EUR`, `language=ru`).

Дальше откройте `/ui` и заполните реальные данные автомобиля (VIN, номер, объём, бак и т.п.) только если они у вас есть.
