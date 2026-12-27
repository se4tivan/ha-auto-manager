"""Shared pytest fixtures.

Environment variables are set before the application modules are imported so
that the cached ``Settings`` object points at an isolated temporary directory.
"""

from __future__ import annotations

import os
import tempfile
import uuid
from collections.abc import Iterator
from pathlib import Path

import pytest

_TMP_ROOT = Path(tempfile.mkdtemp(prefix="haam_tests_"))

os.environ.update(
    {
        "AUTO_MANAGER_ENVIRONMENT": "test",
        "AUTO_MANAGER_API_KEY": "",
        "AUTO_MANAGER_DEBUG": "false",
        "AUTO_MANAGER_AUTO_BACKUP_HOURS": "0",
        "AUTO_MANAGER_DATA_DIR": str(_TMP_ROOT),
        "AUTO_MANAGER_EXPORT_DIR": str(_TMP_ROOT / "exports"),
        "AUTO_MANAGER_BACKUP_DIR": str(_TMP_ROOT / "backups"),
        "AUTO_MANAGER_DOCUMENTS_DIR": str(_TMP_ROOT / "documents"),
    }
)


@pytest.fixture()
def db(tmp_path: Path) -> Iterator:
    """Provide a session bound to a fresh SQLite database with seed data."""

    from app.config import settings
    from app.storage import database

    data_dir = tmp_path / "data"
    settings.database_url = f"sqlite:///{data_dir / 'test.db'}"
    settings.data_dir = data_dir
    settings.export_dir = tmp_path / "exports"
    settings.backup_dir = tmp_path / "backups"
    settings.documents_dir = tmp_path / "documents"
    settings.api_key = ""
    settings.max_upload_mb = 1
    settings.auto_backup_hours = 0
    settings.backup_keep = 14

    database.configure_database(settings.database_url)
    database.init_db()
    session = database.get_session_factory()()
    try:
        yield session
    finally:
        session.rollback()
        session.close()
        database.dispose_database()


@pytest.fixture()
def client(db) -> Iterator:
    from app.main import app
    from fastapi.testclient import TestClient

    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def vehicle_id() -> int:
    return 1


@pytest.fixture()
def second_vehicle_id() -> int:
    return 2


@pytest.fixture()
def unique_name() -> str:
    return f"test-{uuid.uuid4().hex[:8]}"
