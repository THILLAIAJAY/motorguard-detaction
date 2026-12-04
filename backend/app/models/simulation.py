"""Simulation scenarios, simulation events, and security/operator audit log ORM models."""

from datetime import datetime
import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.mixins import JSONBType, TimestampMixin, UUIDPrimaryKeyMixin, utcnow


class SimulationScenario(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Configurable fault-injection scenario for the Virtual Motor Simulator."""

    __tablename__ = "simulation_scenarios"

    name: Mapped[str] = mapped_column(sa.String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    fault_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    parameters: Mapped[dict] = mapped_column(JSONBType, nullable=False, default=dict)
    duration_seconds: Mapped[int | None] = mapped_column(sa.Integer, nullable=True)
    is_active: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    motor_states = relationship("VirtualMotorState", back_populates="scenario")
    events = relationship("SimulationEvent", back_populates="scenario")


class SimulationEvent(UUIDPrimaryKeyMixin, Base):
    """Timeline of fault injections, interlock actions, and simulator state changes."""

    __tablename__ = "simulation_events"
    __table_args__ = (
        sa.Index("ix_simulation_events_motor_id", "motor_id"),
        sa.Index("ix_simulation_events_timestamp", "timestamp"),
        sa.Index("ix_simulation_events_motor_id_timestamp", "motor_id", "timestamp"),
    )

    motor_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("motors.id", ondelete="CASCADE"),
        nullable=False,
    )
    scenario_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("simulation_scenarios.id", ondelete="SET NULL"),
        nullable=True,
    )
    event_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    severity: Mapped[str] = mapped_column(sa.String(16), nullable=False, default="info")
    payload: Mapped[dict] = mapped_column(JSONBType, nullable=False, default=dict)
    triggered_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    timestamp: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=sa.func.now(),
    )

    motor = relationship("Motor", back_populates="simulation_events")
    scenario = relationship("SimulationScenario", back_populates="events")


class AuditLog(UUIDPrimaryKeyMixin, Base):
    """Immutable audit trail for user, simulation, threshold, and interlock actions."""

    __tablename__ = "audit_logs"
    __table_args__ = (
        sa.Index("ix_audit_logs_user_id", "user_id"),
        sa.Index("ix_audit_logs_timestamp", "timestamp"),
    )

    user_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    action: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    resource_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    resource_id: Mapped[str | None] = mapped_column(sa.String(64), nullable=True)
    details: Mapped[dict] = mapped_column(JSONBType, nullable=False, default=dict)
    ip_address: Mapped[str | None] = mapped_column(sa.String(45), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=sa.func.now(),
    )

    user = relationship("User", back_populates="audit_logs")
