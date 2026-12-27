"""Application configuration.

Values are read from environment variables (prefix ``AUTO_MANAGER_``) and an
optional ``.env`` file.  Secrets are never hardcoded in the source tree.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    """Runtime settings for the backend."""

    model_config = SettingsConfigDict(
        env_prefix="AUTO_MANAGER_",
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "HA Auto Manager"
    environment: str = "production"
    debug: bool = False
    host: str = "127.0.0.1"
    port: int = 8650

    database_url: str = "sqlite:///./data/auto_manager.db"
    data_dir: Path = Path("./data")
    export_dir: Path = Path("./data/exports")
    backup_dir: Path = Path("./data/backups")
    documents_dir: Path = Path("./data/documents")

    api_key: str = ""
    cors_origins: list[str] = ["http://localhost:8123", "http://homeassistant.local:8123"]
    max_upload_mb: int = 10
    export_ttl_hours: int = 24
    auto_backup_hours: int = 0
    backup_keep: int = 14
    base_url: str = ""

    @field_validator("cors_origins", mode="before")
    @classmethod
    def _split_origins(cls, value: object) -> object:
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @field_validator("data_dir", "export_dir", "backup_dir", "documents_dir")
    @classmethod
    def _expand_path(cls, value: Path) -> Path:
        return value.expanduser()

    def ensure_directories(self) -> None:
        for directory in (
            self.data_dir,
            self.export_dir,
            self.backup_dir,
            self.documents_dir,
        ):
            directory.mkdir(parents=True, exist_ok=True)

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024

    @property
    def sqlite_path(self) -> Path | None:
        if self.database_url.startswith("sqlite:///"):
            raw = self.database_url.removeprefix("sqlite:///")
            if raw == ":memory:":
                return None
            return Path(raw).expanduser()
        return None


@lru_cache
def get_settings() -> Settings:
    settings = Settings()
    settings.ensure_directories()
    return settings


settings = get_settings()
