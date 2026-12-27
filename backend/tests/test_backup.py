"""Backup creation, integrity verification and guarded restore."""

from __future__ import annotations

import json
import zipfile

import pytest
from app.api.schemas.vehicles import VehicleUpdate
from app.config import settings
from app.core.backup import (
    create_backup,
    list_backups,
    resolve_backup_path,
    restore_backup,
    verify_backup,
)
from app.core.exceptions import NotFoundError, ValidationError
from app.storage.database import get_session_factory
from app.storage.models import Vehicle
from app.vehicles.service import update_vehicle
from sqlalchemy import select


def test_backup_manifest_and_listing(db) -> None:
    db.commit()
    created = create_backup()

    assert created["filename"].startswith("auto_manager_backup_")
    path = resolve_backup_path(created["filename"])
    assert path.is_file()

    manifest = verify_backup(path)
    assert manifest["valid"] is True
    assert "auto_manager.db" in manifest["files"]

    listed = list_backups()
    assert any(item["filename"] == created["filename"] for item in listed)


def test_tampered_backup_is_rejected(db) -> None:
    settings.backup_dir.mkdir(parents=True, exist_ok=True)
    path = settings.backup_dir / "auto_manager_backup_20240101_000000.zip"
    manifest = {"files": {"auto_manager.db": {"sha256": "0" * 64, "size": 3}}}
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("manifest.json", json.dumps(manifest))
        archive.writestr("auto_manager.db", b"bad")

    with pytest.raises(ValidationError):
        verify_backup(path)


def test_restore_requires_confirmation_and_restores_data(db) -> None:
    update_vehicle(db, 1, VehicleUpdate(notes="before backup"))
    db.commit()
    created = create_backup()

    update_vehicle(db, 1, VehicleUpdate(notes="after backup"))
    db.commit()

    with pytest.raises(ValidationError):
        restore_backup(created["filename"], confirm=False)

    result = restore_backup(created["filename"], confirm=True)
    assert result["restored"] is True
    assert result["safety_copy"].startswith("before_restore_")

    session = get_session_factory()()
    try:
        vehicle = session.scalar(select(Vehicle).where(Vehicle.id == 1))
        assert vehicle is not None
        assert vehicle.notes == "before backup"
    finally:
        session.close()


def test_resolve_backup_path_traversal(db) -> None:
    with pytest.raises(ValidationError):
        resolve_backup_path("../auto_manager_backup_20240101_000000.zip")
    with pytest.raises(NotFoundError):
        resolve_backup_path("auto_manager_backup_20240101_000000.zip")
