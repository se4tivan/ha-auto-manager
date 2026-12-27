"""Database engine, session factory and initialisation helpers."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from decimal import Decimal
from pathlib import Path
from typing import Any

from sqlalchemy import create_engine, event, inspect, select, text
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

from app.config import settings
from app.storage.models import Base

_engine: Engine | None = None
_session_factory: sessionmaker[Session] | None = None


def _make_engine(url: str | None = None) -> Engine:
    database_url = url or settings.database_url
    connect_args: dict[str, Any] = {}
    if database_url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
        if database_url.startswith("sqlite:///"):
            raw = database_url.removeprefix("sqlite:///")
            if raw != ":memory:":
                Path(raw).expanduser().parent.mkdir(parents=True, exist_ok=True)
    engine = create_engine(database_url, connect_args=connect_args, pool_pre_ping=True)

    if database_url.startswith("sqlite"):

        @event.listens_for(engine, "connect")
        def _set_sqlite_pragma(dbapi_connection: Any, _: Any) -> None:
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.close()

    return engine


def get_engine() -> Engine:
    global _engine
    if _engine is None:
        _engine = _make_engine()
    return _engine


def get_session_factory() -> sessionmaker[Session]:
    global _session_factory
    if _session_factory is None:
        _session_factory = sessionmaker(
            bind=get_engine(), autoflush=False, autocommit=False, expire_on_commit=False
        )
    return _session_factory


def configure_database(url: str) -> None:
    """Recreate engine/session factory (used by tests and backup restore)."""

    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = _make_engine(url)
    _session_factory = sessionmaker(
        bind=_engine, autoflush=False, autocommit=False, expire_on_commit=False
    )


def dispose_database() -> None:
    global _engine, _session_factory
    if _engine is not None:
        _engine.dispose()
    _engine = None
    _session_factory = None


def get_db() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
    finally:
        session.close()


@contextmanager
def session_scope() -> Iterator[Session]:
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def init_db() -> None:
    """Create the schema if it does not exist and seed defaults."""

    from app.core.constants import DEFAULT_SETTINGS
    from app.storage.models import ApplicationSettings, Vehicle

    engine = get_engine()
    Base.metadata.create_all(bind=engine)
    # Lightweight compatibility migration for existing SQLite/PostgreSQL
    # installations where ``create_all`` does not add new columns.
    columns = {column["name"] for column in inspect(engine).get_columns("vehicles")}
    if "fuel_type" not in columns:
        with engine.begin() as connection:
            connection.execute(text("ALTER TABLE vehicles ADD COLUMN fuel_type VARCHAR(32)"))

    with session_scope() as session:
        existing = session.scalar(select(ApplicationSettings).limit(1))
        if existing is None:
            for key, value in DEFAULT_SETTINGS.items():
                session.add(ApplicationSettings(key=key, value=value))

        vehicles = session.scalars(select(Vehicle)).all()
        if not vehicles:
            session.add_all(
                [
                    Vehicle(
                        name="Demo Car 1 (2020)",
                        make="Demo",
                        model="Car 1",
                        year=2020,
                        tank_capacity=Decimal("50"),
                        fuel_type="АИ95",
                        initial_odometer=0,
                        current_odometer=0,
                        currency="EUR",
                    ),
                    Vehicle(
                        name="Demo Car 2 (2021)",
                        make="Demo",
                        model="Car 2",
                        year=2021,
                        tank_capacity=Decimal("45"),
                        fuel_type="АИ92",
                        initial_odometer=0,
                        current_odometer=0,
                        currency="EUR",
                    ),
                ]
            )
