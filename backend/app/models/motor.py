"""Motor asset, virtual motor state, and threshold ORM models."""

from datetime import datetime
import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.mixins import (
    CriticalityLevel,
    InsulationClass,
    MotorStatus,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    utcnow,
)


class Motor(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Virtual industrial motor asset specification and status."""

    __tablename__ = "motors"
    __table_args__ = (
        sa.CheckConstraint(
            "insulation_class IN ('A', 'B', 'F', 'H')",
            name="valid_insulation_class",
        ),
        sa.CheckConstraint(
            "criticality IN ('low', 'medium', 'high', 'critical')",
            name="valid_motor_criticality",
        ),
        sa.CheckConstraint(
            "status IN ('running', 'idle', 'warning', 'critical', 'tripped', 'maintenance')",
            name="valid_motor_status",
        ),
    )

    motor_code: Mapped[str] = mapped_column(sa.String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    location: Mapped[str] = mapped_column(sa.String(128), nullable=False)
    zone: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    manufacturer: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    model_number: Mapped[str | None] = mapped_column(sa.String(100), nullable=True)
    serial_number: Mapped[str | None] = mapped_column(sa.String(100), unique=True, nullable=True)

    # Nameplate / electrical & thermal specifications
    rated_power_kw: Mapped[float] = mapped_column(sa.Float, nullable=False)
    rated_current_a: Mapped[float] = mapped_column(sa.Float, nullable=False)
    rated_voltage_v: Mapped[float] = mapped_column(sa.Float, nullable=False)
    rated_rpm: Mapped[int] = mapped_column(sa.Integer, nullable=False)
    insulation_class: Mapped[str] = mapped_column(
        sa.String(8),
        nullable=False,
        default=InsulationClass.F.value,
        server_default=InsulationClass.F.value,
    )
    criticality: Mapped[str] = mapped_column(
        sa.String(16),
        nullable=False,
        default=CriticalityLevel.MEDIUM.value,
        server_default=CriticalityLevel.MEDIUM.value,
    )
    status: Mapped[str] = mapped_column(
        sa.String(24),
        nullable=False,
        default=MotorStatus.RUNNING.value,
        server_default=MotorStatus.RUNNING.value,
        index=True,
    )
    is_simulated: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    installed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    virtual_state = relationship(
        "VirtualMotorState",
        back_populates="motor",
        uselist=False,
        cascade="all, delete-orphan",
    )
    sensor_readings = relationship(
        "SensorReading",
        back_populates="motor",
        cascade="all, delete-orphan",
    )
    thresholds = relationship(
        "Threshold",
        back_populates="motor",
        cascade="all, delete-orphan",
    )
    alerts = relationship(
        "Alert",
        back_populates="motor",
        cascade="all, delete-orphan",
    )
    predictions = relationship(
        "Prediction",
        back_populates="motor",
        cascade="all, delete-orphan",
    )
    work_orders = relationship(
        "WorkOrder",
        back_populates="motor",
        cascade="all, delete-orphan",
    )
    maintenance_logs = relationship(
        "MaintenanceLog",
        back_populates="motor",
        cascade="all, delete-orphan",
    )
    simulation_events = relationship(
        "SimulationEvent",
        back_populates="motor",
        cascade="all, delete-orphan",
    )


class VirtualMotorState(UUIDPrimaryKeyMixin, Base):
    """Current live state of each simulated motor in the Virtual Motor Simulator."""

    __tablename__ = "virtual_motor_state"
    __table_args__ = (
        sa.Index("ix_virtual_motor_state_motor_id", "motor_id"),
    )

    motor_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("motors.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    scenario_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("simulation_scenarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    operating_mode: Mapped[str] = mapped_column(
        sa.String(24), nullable=False, default="running", server_default="running"
    )
    is_running: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    sim_tick: Mapped[int] = mapped_column(sa.BigInteger, nullable=False, default=0, server_default="0")
    load_pct: Mapped[float] = mapped_column(sa.Float, nullable=False, default=65.0)
    target_load_pct: Mapped[float] = mapped_column(sa.Float, nullable=False, default=65.0)
    speed_rpm: Mapped[float] = mapped_column(sa.Float, nullable=False, default=1480.0)
    stator_temp_c: Mapped[float] = mapped_column(sa.Float, nullable=False, default=55.0)
    bearing_temp_c: Mapped[float] = mapped_column(sa.Float, nullable=False, default=45.0)
    ambient_temp_c: Mapped[float] = mapped_column(sa.Float, nullable=False, default=26.0)
    cooling_efficiency: Mapped[float] = mapped_column(sa.Float, nullable=False, default=1.0)
    active_fault: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    fault_severity: Mapped[float] = mapped_column(sa.Float, nullable=False, default=0.0)
    last_tick_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utcnow, server_default=sa.func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        onupdate=utcnow,
        server_default=sa.func.now(),
    )

    motor = relationship("Motor", back_populates="virtual_state")
    scenario = relationship("SimulationScenario", back_populates="motor_states")


class Threshold(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Thermal and electrical warning/critical/trip thresholds per motor or global."""

    __tablename__ = "thresholds"
    __table_args__ = (
        sa.Index("ix_thresholds_motor_id", "motor_id"),
    )

    motor_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("motors.id", ondelete="CASCADE"),
        nullable=True,
    )
    metric_name: Mapped[str] = mapped_column(sa.String(64), nullable=False, index=True)
    warning_value: Mapped[float] = mapped_column(sa.Float, nullable=False)
    critical_value: Mapped[float] = mapped_column(sa.Float, nullable=False)
    trip_value: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    hysteresis_value: Mapped[float] = mapped_column(sa.Float, nullable=False, default=2.0)
    duration_seconds: Mapped[int] = mapped_column(sa.Integer, nullable=False, default=5)
    auto_interlock_enabled: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    is_active: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    motor = relationship("Motor", back_populates="thresholds")
