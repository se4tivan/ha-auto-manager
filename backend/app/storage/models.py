"""SQLAlchemy 2.x ORM models.

Money is stored with ``Numeric`` (backed by ``Decimal`` in Python); floats are
never used for financial values.  Every historical table keeps created/updated
timestamps and all destructive operations are written to ``audit_log``.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Time,
    UniqueConstraint,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

MONEY = Numeric(14, 2)
PRICE = Numeric(12, 4)
QUANTITY = Numeric(12, 3)
ODOMETER = Numeric(12, 1)


def utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False
    )


class Vehicle(TimestampMixin, Base):
    __tablename__ = "vehicles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    make: Mapped[str | None] = mapped_column(String(80))
    model: Mapped[str | None] = mapped_column(String(80))
    year: Mapped[int | None] = mapped_column(Integer)
    vin: Mapped[str | None] = mapped_column(String(32))
    registration_number: Mapped[str | None] = mapped_column(String(32))
    engine_volume: Mapped[Decimal | None] = mapped_column(QUANTITY)
    engine_type: Mapped[str | None] = mapped_column(String(40))
    transmission_type: Mapped[str | None] = mapped_column(String(40))
    tank_capacity: Mapped[Decimal | None] = mapped_column(QUANTITY)
    fuel_type: Mapped[str | None] = mapped_column(String(32))
    initial_odometer: Mapped[Decimal] = mapped_column(ODOMETER, default=Decimal("0"))
    current_odometer: Mapped[Decimal] = mapped_column(ODOMETER, default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    distance_unit: Mapped[str] = mapped_column(String(10), default="km")
    fuel_unit: Mapped[str] = mapped_column(String(10), default="L")
    notes: Mapped[str | None] = mapped_column(Text)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    mileage_records: Mapped[list[MileageRecord]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    fuel_records: Mapped[list[FuelRecord]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    oil_changes: Mapped[list[OilChange]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    maintenance_records: Mapped[list[MaintenanceRecord]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    repair_records: Mapped[list[RepairRecord]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    expenses: Mapped[list[ExpenseRecord]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    schedules: Mapped[list[MaintenanceSchedule]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )
    attachments: Mapped[list[Attachment]] = relationship(
        back_populates="vehicle", cascade="all, delete-orphan"
    )


class MileageRecord(TimestampMixin, Base):
    __tablename__ = "mileage_records"
    __table_args__ = (Index("ix_mileage_vehicle_date", "vehicle_id", "event_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    odometer: Mapped[Decimal] = mapped_column(ODOMETER, nullable=False)
    source: Mapped[str] = mapped_column(String(32), default="manual")
    note: Mapped[str | None] = mapped_column(Text)

    vehicle: Mapped[Vehicle] = relationship(back_populates="mileage_records")


class FuelRecord(TimestampMixin, Base):
    __tablename__ = "fuel_records"
    __table_args__ = (Index("ix_fuel_vehicle_date", "vehicle_id", "event_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    event_time: Mapped[time | None] = mapped_column(Time)
    odometer: Mapped[Decimal] = mapped_column(ODOMETER, nullable=False)
    liters: Mapped[Decimal] = mapped_column(QUANTITY, nullable=False)
    price_per_liter: Mapped[Decimal] = mapped_column(PRICE, nullable=False)
    total_cost: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    fuel_type: Mapped[str | None] = mapped_column(String(32))
    station_id: Mapped[int | None] = mapped_column(ForeignKey("fuel_stations.id"))
    station_name: Mapped[str | None] = mapped_column(String(120))
    is_full_tank: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    missed_previous: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)

    vehicle: Mapped[Vehicle] = relationship(back_populates="fuel_records")


class OilChange(TimestampMixin, Base):
    __tablename__ = "oil_changes"
    __table_args__ = (Index("ix_oil_vehicle_date", "vehicle_id", "event_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    odometer: Mapped[Decimal] = mapped_column(ODOMETER, nullable=False)
    brand: Mapped[str | None] = mapped_column(String(80))
    oil_name: Mapped[str | None] = mapped_column(String(120))
    viscosity: Mapped[str | None] = mapped_column(String(20))
    volume_l: Mapped[Decimal | None] = mapped_column(QUANTITY)
    oil_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    filter_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    labor_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    total_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    service_provider_id: Mapped[int | None] = mapped_column(ForeignKey("service_providers.id"))
    service_name: Mapped[str | None] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(Text)
    interval_km: Mapped[Decimal | None] = mapped_column(ODOMETER)
    interval_months: Mapped[int | None] = mapped_column(Integer)
    next_odometer: Mapped[Decimal | None] = mapped_column(ODOMETER)
    next_date: Mapped[date | None] = mapped_column(Date)

    vehicle: Mapped[Vehicle] = relationship(back_populates="oil_changes")


class MaintenanceRecord(TimestampMixin, Base):
    __tablename__ = "maintenance_records"
    __table_args__ = (Index("ix_maintenance_vehicle_date", "vehicle_id", "event_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(40), default="maintenance")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    odometer: Mapped[Decimal] = mapped_column(ODOMETER, nullable=False)
    parts_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    labor_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    total_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    service_provider_id: Mapped[int | None] = mapped_column(ForeignKey("service_providers.id"))
    service_name: Mapped[str | None] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(Text)

    vehicle: Mapped[Vehicle] = relationship(back_populates="maintenance_records")

    if TYPE_CHECKING:
        # Line items are loaded explicitly by the maintenance manager; the
        # column itself lives in ``service_items`` (polymorphic parent).
        items: list[ServiceItem]


class RepairRecord(TimestampMixin, Base):
    __tablename__ = "repair_records"
    __table_args__ = (Index("ix_repair_vehicle_date", "vehicle_id", "event_date"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    category: Mapped[str] = mapped_column(String(40), default="repair")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str | None] = mapped_column(Text)
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    odometer: Mapped[Decimal] = mapped_column(ODOMETER, nullable=False)
    parts_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    labor_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    total_cost: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    service_provider_id: Mapped[int | None] = mapped_column(ForeignKey("service_providers.id"))
    service_name: Mapped[str | None] = mapped_column(String(120))
    note: Mapped[str | None] = mapped_column(Text)

    vehicle: Mapped[Vehicle] = relationship(back_populates="repair_records")

    if TYPE_CHECKING:
        items: list[ServiceItem]


class ServiceItem(TimestampMixin, Base):
    """Line item of a maintenance or repair order (polymorphic by type+id)."""

    __tablename__ = "service_items"
    __table_args__ = (Index("ix_service_item_parent", "parent_type", "parent_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    parent_type: Mapped[str] = mapped_column(String(20), nullable=False)
    parent_id: Mapped[int] = mapped_column(Integer, nullable=False)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    part_number: Mapped[str | None] = mapped_column(String(80))
    quantity: Mapped[Decimal] = mapped_column(QUANTITY, default=Decimal("1"))
    unit_price: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))
    amount: Mapped[Decimal] = mapped_column(MONEY, default=Decimal("0"))


class ExpenseRecord(TimestampMixin, Base):
    """Unified expense ledger.

    Fuel/oil/maintenance/repair costs are mirrored here with ``source_type`` and
    ``source_id``; a unique constraint guarantees they are counted exactly once.
    """

    __tablename__ = "expense_records"
    __table_args__ = (
        Index("ix_expense_vehicle_date", "vehicle_id", "event_date"),
        UniqueConstraint("source_type", "source_id", name="uq_expense_source"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    event_date: Mapped[date] = mapped_column(Date, nullable=False)
    odometer: Mapped[Decimal | None] = mapped_column(ODOMETER)
    category: Mapped[str] = mapped_column(String(40), nullable=False)
    amount: Mapped[Decimal] = mapped_column(MONEY, nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    description: Mapped[str | None] = mapped_column(String(255))
    note: Mapped[str | None] = mapped_column(Text)
    source_type: Mapped[str] = mapped_column(String(20), default="manual", nullable=False)
    source_id: Mapped[int | None] = mapped_column(Integer)

    vehicle: Mapped[Vehicle] = relationship(back_populates="expenses")


class MaintenanceSchedule(TimestampMixin, Base):
    __tablename__ = "maintenance_schedules"
    __table_args__ = (Index("ix_schedule_vehicle_active", "vehicle_id", "is_active"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    category: Mapped[str] = mapped_column(String(40), default="maintenance")
    interval_km: Mapped[Decimal | None] = mapped_column(ODOMETER)
    interval_months: Mapped[int | None] = mapped_column(Integer)
    specific_date: Mapped[date | None] = mapped_column(Date)
    specific_odometer: Mapped[Decimal | None] = mapped_column(ODOMETER)
    remind_before_km: Mapped[Decimal] = mapped_column(ODOMETER, default=Decimal("500"))
    remind_before_days: Mapped[int] = mapped_column(Integer, default=30)
    last_service_date: Mapped[date | None] = mapped_column(Date)
    last_odometer: Mapped[Decimal | None] = mapped_column(ODOMETER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    note: Mapped[str | None] = mapped_column(Text)

    vehicle: Mapped[Vehicle] = relationship(back_populates="schedules")
    reminders: Mapped[list[MaintenanceReminder]] = relationship(
        back_populates="schedule", cascade="all, delete-orphan"
    )


class MaintenanceReminder(TimestampMixin, Base):
    __tablename__ = "maintenance_reminders"
    __table_args__ = (Index("ix_reminder_schedule_status", "schedule_id", "status"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    schedule_id: Mapped[int | None] = mapped_column(
        ForeignKey("maintenance_schedules.id", ondelete="CASCADE")
    )
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="pending")
    due_date: Mapped[date | None] = mapped_column(Date)
    due_odometer: Mapped[Decimal | None] = mapped_column(ODOMETER)
    message: Mapped[str] = mapped_column(String(255), default="")
    notified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))

    schedule: Mapped[MaintenanceSchedule | None] = relationship(back_populates="reminders")


class ServiceProvider(TimestampMixin, Base):
    __tablename__ = "service_providers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    address: Mapped[str | None] = mapped_column(String(255))
    phone: Mapped[str | None] = mapped_column(String(40))
    note: Mapped[str | None] = mapped_column(Text)


class FuelStation(TimestampMixin, Base):
    __tablename__ = "fuel_stations"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    address: Mapped[str | None] = mapped_column(String(255))
    brand: Mapped[str | None] = mapped_column(String(80))
    note: Mapped[str | None] = mapped_column(Text)


class VehicleDocument(TimestampMixin, Base):
    __tablename__ = "vehicle_documents"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int] = mapped_column(
        ForeignKey("vehicles.id", ondelete="CASCADE"), nullable=False
    )
    doc_type: Mapped[str] = mapped_column(String(40), default="other")
    title: Mapped[str] = mapped_column(String(160), nullable=False)
    number: Mapped[str | None] = mapped_column(String(80))
    issued_on: Mapped[date | None] = mapped_column(Date)
    expires_on: Mapped[date | None] = mapped_column(Date)
    attachment_id: Mapped[int | None] = mapped_column(
        ForeignKey("attachments.id", ondelete="SET NULL")
    )
    note: Mapped[str | None] = mapped_column(Text)


class Attachment(TimestampMixin, Base):
    __tablename__ = "attachments"
    __table_args__ = (Index("ix_attachment_vehicle", "vehicle_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    vehicle_id: Mapped[int | None] = mapped_column(ForeignKey("vehicles.id", ondelete="CASCADE"))
    event_type: Mapped[str | None] = mapped_column(String(40))
    event_id: Mapped[int | None] = mapped_column(Integer)
    original_name: Mapped[str] = mapped_column(String(255), nullable=False)
    stored_name: Mapped[str] = mapped_column(String(255), nullable=False, unique=True)
    relative_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(120), default="application/octet-stream")
    size_bytes: Mapped[int] = mapped_column(Integer, default=0)
    sha256: Mapped[str] = mapped_column(String(64), default="")

    vehicle: Mapped[Vehicle | None] = relationship(back_populates="attachments")


class AuditLog(Base):
    __tablename__ = "audit_log"
    __table_args__ = (Index("ix_audit_entity", "entity", "entity_id"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    entity: Mapped[str] = mapped_column(String(40), nullable=False)
    entity_id: Mapped[int] = mapped_column(Integer, nullable=False)
    action: Mapped[str] = mapped_column(String(20), nullable=False)
    actor: Mapped[str] = mapped_column(String(80), default="api")
    before_json: Mapped[str | None] = mapped_column(Text)
    after_json: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utcnow, nullable=False
    )


class ApplicationSettings(TimestampMixin, Base):
    __tablename__ = "application_settings"

    key: Mapped[str] = mapped_column(String(64), primary_key=True)
    value: Mapped[str] = mapped_column(Text, nullable=False)
