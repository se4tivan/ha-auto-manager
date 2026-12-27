"""Database + documents backup and guarded restore."""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import sqlite3
import tempfile
import zipfile
from datetime import UTC, datetime
from pathlib import Path

from app.config import settings
from app.core.exceptions import NotFoundError, ValidationError
from app.core.security import signed_download_url
from app.storage.database import (
    configure_database,
    dispose_database,
    init_db,
)

BACKUP_RE = re.compile(r"^auto_manager_backup_\d{8}_\d{6}(?:_\d+)?\.zip$")


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _sqlite_snapshot(target: Path) -> None:
    sqlite_path = settings.sqlite_path
    if sqlite_path is None or not sqlite_path.exists():
        raise ValidationError("Резервное копирование поддерживается только для SQLite")
    source = sqlite3.connect(str(sqlite_path))
    destination = sqlite3.connect(str(target))
    try:
        source.backup(destination)
    finally:
        destination.close()
        source.close()


def create_backup() -> dict:
    settings.backup_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(UTC).strftime("%Y%m%d_%H%M%S")
    filename = f"auto_manager_backup_{stamp}.zip"
    path = settings.backup_dir / filename
    suffix = 1
    while path.exists():
        filename = f"auto_manager_backup_{stamp}_{suffix}.zip"
        path = settings.backup_dir / filename
        suffix += 1

    manifest: dict = {
        "created_at": datetime.now(UTC).isoformat(),
        "app": settings.app_name,
        "database_url": settings.database_url.split("://", 1)[0],
        "files": {},
    }
    db_name = "auto_manager.db"
    with tempfile.TemporaryDirectory(prefix="haam_backup_") as tmp:
        tmp_db = Path(tmp) / db_name
        _sqlite_snapshot(tmp_db)
        files: list[tuple[Path, str]] = [(tmp_db, db_name)]
        for file in sorted(settings.documents_dir.rglob("*")):
            if file.is_file():
                relative = file.relative_to(settings.documents_dir.resolve())
                files.append((file, f"documents/{relative.as_posix()}"))
        for source, archive_name in files:
            manifest["files"][archive_name] = {
                "sha256": _sha256(source),
                "size": source.stat().st_size,
            }
        manifest_bytes = json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8")
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            archive.writestr("manifest.json", manifest_bytes)
            for source, archive_name in files:
                archive.write(source, archive_name)

    _cleanup_backups()
    return {
        "filename": filename,
        "size_bytes": path.stat().st_size,
        "created_at": datetime.now(UTC),
        "sha256": _sha256(path),
        "download_url": signed_download_url("/api/v1/backup/download", filename),
    }


def list_backups() -> list[dict]:
    settings.backup_dir.mkdir(parents=True, exist_ok=True)
    result = []
    for path in sorted(settings.backup_dir.glob("auto_manager_backup_*.zip"), reverse=True):
        stat = path.stat()
        result.append(
            {
                "filename": path.name,
                "size_bytes": stat.st_size,
                "created_at": datetime.fromtimestamp(stat.st_mtime, UTC),
                "sha256": _sha256(path),
                "download_url": signed_download_url("/api/v1/backup/download", path.name),
            }
        )
    return result


def resolve_backup_path(filename: str) -> Path:
    if not BACKUP_RE.fullmatch(filename):
        raise ValidationError("Некорректное имя резервной копии")
    path = (settings.backup_dir / filename).resolve()
    if path.parent != settings.backup_dir.resolve() or not path.is_file():
        raise NotFoundError("Резервная копия не найдена")
    return path


def verify_backup(path: Path) -> dict:
    with zipfile.ZipFile(path) as archive:
        try:
            manifest = json.loads(archive.read("manifest.json"))
        except (KeyError, json.JSONDecodeError) as exc:
            raise ValidationError("В архиве отсутствует корректный manifest.json") from exc
        files = manifest.get("files", {})
        if "auto_manager.db" not in files:
            raise ValidationError("В резервной копии нет базы данных")
        for name, meta in files.items():
            try:
                data = archive.read(name)
            except KeyError as exc:
                raise ValidationError(f"В архиве отсутствует файл {name}") from exc
            if hashlib.sha256(data).hexdigest() != meta.get("sha256"):
                raise ValidationError(f"Нарушена целостность файла {name}")
        manifest["valid"] = True
        return manifest


def restore_backup(filename: str, *, confirm: bool) -> dict:
    if not confirm:
        raise ValidationError(
            "Восстановление перезапишет текущую базу. Передайте confirm=true для подтверждения."
        )
    path = resolve_backup_path(filename)
    manifest = verify_backup(path)
    settings.backup_dir.mkdir(parents=True, exist_ok=True)
    safety = settings.backup_dir / f"before_restore_{datetime.now(UTC):%Y%m%d_%H%M%S}.db"
    sqlite_path = settings.sqlite_path
    if sqlite_path is None:
        raise ValidationError("Восстановление поддерживается только для SQLite")
    if sqlite_path.exists():
        shutil.copy2(sqlite_path, safety)

    restore_docs = settings.documents_dir
    try:
        with (
            zipfile.ZipFile(path) as archive,
            tempfile.TemporaryDirectory(prefix="haam_restore_") as tmp,
        ):
            temp_db = Path(tmp) / "auto_manager.db"
            with archive.open("auto_manager.db") as source, temp_db.open("wb") as target:
                shutil.copyfileobj(source, target)
            dispose_database()
            sqlite_path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(temp_db, sqlite_path)
            restore_docs.mkdir(parents=True, exist_ok=True)
            for name in archive.namelist():
                if not name.startswith("documents/") or name.endswith("/"):
                    continue
                relative = Path(name).relative_to("documents")
                candidate = (restore_docs / relative).resolve()
                try:
                    candidate.relative_to(restore_docs.resolve())
                except ValueError as exc:
                    raise ValidationError("Некорректный путь в архиве") from exc
                candidate.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as source, candidate.open("wb") as target:
                    shutil.copyfileobj(source, target)
        configure_database(settings.database_url)
        init_db()
    except Exception:
        dispose_database()
        if safety.exists() and sqlite_path is not None:
            shutil.copy2(safety, sqlite_path)
        configure_database(settings.database_url)
        raise
    return {
        "restored": True,
        "manifest": {key: value for key, value in manifest.items() if key != "files"},
        "safety_copy": safety.name,
    }


def _cleanup_backups() -> None:
    backups = sorted(
        settings.backup_dir.glob("auto_manager_backup_*.zip"),
        key=lambda path: path.stat().st_mtime,
        reverse=True,
    )
    for path in backups[settings.backup_keep :]:
        path.unlink(missing_ok=True)
