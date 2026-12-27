"""HA Auto Manager backend entry point."""

from __future__ import annotations

import asyncio
import logging
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from app.api.routes import expenses, family, fuel, maintenance, mileage, reports, system
from app.api.routes import vehicles as vehicles_routes
from app.config import settings
from app.core.backup import create_backup, list_backups
from app.core.exceptions import install_exception_handlers
from app.storage.database import init_db

VERSION = "1.0.0"
STATIC_DIR = Path(__file__).resolve().parent / "static"
#: The single-page UI is small; make browsers revalidate so an updated build
#: is picked up immediately instead of being served from cache.
UI_CACHE_HEADERS = {"Cache-Control": "no-store, no-cache, must-revalidate", "Pragma": "no-cache"}

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
)
logger = logging.getLogger("auto_manager")


async def _backup_loop() -> None:
    interval = settings.auto_backup_hours * 3600
    if interval <= 0:
        return
    await asyncio.sleep(10)
    while True:
        try:
            backups = list_backups()
            latest = max((item["created_at"] for item in backups), default=None)
            should_run = latest is None or (
                (datetime.now(UTC) - latest).total_seconds() >= interval
            )
            if should_run:
                result = await asyncio.to_thread(create_backup)
                logger.info("Автоматическая резервная копия: %s", result["filename"])
        except Exception:  # pragma: no cover - background safety
            logger.exception("Не удалось создать автоматическую резервную копию")
        await asyncio.sleep(interval)


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings.ensure_directories()
    init_db()
    task = asyncio.create_task(_backup_loop())
    logger.info("HA Auto Manager %s запущен", VERSION)
    try:
        yield
    finally:
        task.cancel()
        with suppress(asyncio.CancelledError):
            await task


app = FastAPI(
    title=settings.app_name,
    version=VERSION,
    description=(
        "Учёт пробега, топлива, обслуживания, ремонтов и расходов автомобилей. "
        "REST API для Home Assistant и веб-интерфейса."
    ),
    lifespan=lifespan,
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
)
app.state.logger = logger
install_exception_handlers(app)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["GET", "POST", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Content-Type", "X-API-Key", "Authorization"],
)


@app.get("/", include_in_schema=False, response_model=None)
def index():
    index_file = STATIC_DIR / "index.html"
    if index_file.is_file():
        return FileResponse(index_file, media_type="text/html", headers=UI_CACHE_HEADERS)
    return RedirectResponse("/api/docs")


@app.get("/ui", include_in_schema=False, response_model=None)
def ui() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html", media_type="text/html", headers=UI_CACHE_HEADERS)


@app.get("/health", tags=["system"])
def root_health() -> dict:
    return {"status": "ok", "version": VERSION}


if STATIC_DIR.is_dir():
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

api_prefix = "/api/v1"
app.include_router(vehicles_routes.router, prefix=api_prefix)
app.include_router(mileage.router, prefix=api_prefix)
app.include_router(fuel.router, prefix=api_prefix)
app.include_router(maintenance.router, prefix=api_prefix)
app.include_router(expenses.router, prefix=api_prefix)
app.include_router(family.router, prefix=api_prefix)
app.include_router(reports.router, prefix=api_prefix)
app.include_router(reports.download_router, prefix=api_prefix)
app.include_router(system.router, prefix=api_prefix)
app.include_router(system.public_router, prefix=api_prefix)
