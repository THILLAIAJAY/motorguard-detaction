"""Alerts, maintenance work orders, and maintenance log ORM models."""

from datetime import datetime
import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.mixins import (
    AlertSeverity,
    AlertStatus,
    JSONBType,
    TimestampMixin,
    UUIDPrimaryKeyMixin,
    WorkOrderStatus,
    utcnow,
)


class Alert(UUIDPrimaryKeyMixin, Base):
    """Thermal, electrical, or ML-predicted overheating alert."""

    __tablename__ = "alerts"
    __table_args__ = (
        sa.Index("ix_alerts_motor_id", "motor_id"),
        sa.Index("ix_alerts_timestamp", "timestamp"),
        sa.Index("ix_alerts_severity", "severity"),
        sa.Index("ix_alerts_status", "status"),
        sa.Index("ix_alerts_motor_status", "motor_id", "status"),
        sa.CheckConstraint(
            "severity IN ('info', 'warning', 'critical', 'emergency')",
            name="valid_alert_severity",
        ),
        sa.CheckConstraint(
            "status IN ('active', 'acknowledged', 'resolved', 'suppressed')",
            name="valid_alert_status",
        ),
    )

    motor_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("motors.id", ondelete="CASCADE"),
        nullable=False,
    )
    threshold_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("thresholds.id", ondelete="SET NULL"),
        nullable=True,
    )
    prediction_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("predictions.id", ondelete="SET NULL"),
        nullable=True,
    )
    severity: Mapped[str] = mapped_column(
        sa.String(16), nullable=False, default=AlertSeverity.WARNING.value
    )
    alert_type: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    message: Mapped[str] = mapped_column(sa.Text, nullable=False)
    status: Mapped[str] = mapped_column(
        sa.String(24),
        nullable=False,
        default=AlertStatus.ACTIVE.value,
        server_default=AlertStatus.ACTIVE.value,
    )
    probability: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    recommended_action: Mapped[str] = mapped_column(sa.Text, nullable=False)
    metric_value: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    threshold_value: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    acknowledged_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    resolved_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    timestamp: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=sa.func.now(),
    )

    motor = relationship("Motor", back_populates="alerts")
    prediction = relationship("Prediction", back_populates="alerts")
    work_orders = relationship("WorkOrder", back_populates="alert")


class WorkOrder(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Corrective or preventive maintenance work order triggered for a motor."""

    __tablename__ = "work_orders"
    __table_args__ = (
        sa.Index("ix_work_orders_motor_id", "motor_id"),
        sa.Index("ix_work_orders_status", "status"),
        sa.CheckConstraint(
            "status IN ('open', 'assigned', 'in_progress', 'completed', 'cancelled')",
            name="valid_work_order_status",
        ),
        sa.CheckConstraint(
            "priority IN ('low', 'medium', 'high', 'urgent')",
            name="valid_work_order_priority",
        ),
    )

    work_order_number: Mapped[str] = mapped_column(sa.String(32), unique=True, nullable=False)
    motor_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("motors.id", ondelete="CASCADE"),
        nullable=False,
    )
    alert_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("alerts.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(sa.String(200), nullable=False)
    description: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    priority: Mapped[str] = mapped_column(sa.String(16), nullable=False, default="medium")
    status: Mapped[str] = mapped_column(
        sa.String(24),
        nullable=False,
        default=WorkOrderStatus.OPEN.value,
        server_default=WorkOrderStatus.OPEN.value,
    )
    assignee_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    root_cause: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    corrective_action: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    downtime_minutes: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    due_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    started_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    completed_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)

    motor = relationship("Motor", back_populates="work_orders")
    alert = relationship("Alert", back_populates="work_orders")
    assignee = relationship("User", foreign_keys=[assignee_id], back_populates="assigned_work_orders")
    maintenance_logs = relationship("MaintenanceLog", back_populates="work_order")


class MaintenanceLog(UUIDPrimaryKeyMixin, Base):
    """Completed maintenance activity and historical downtime log."""

    __tablename__ = "maintenance_logs"
    __table_args__ = (
        sa.Index("ix_maintenance_logs_motor_id", "motor_id"),
        sa.Index("ix_maintenance_logs_performed_at", "performed_at"),
    )

    motor_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("motors.id", ondelete="CASCADE"),
        nullable=False,
    )
    work_order_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("work_orders.id", ondelete="SET NULL"),
        nullable=True,
    )
    performed_by: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    maintenance_type: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    summary: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    notes: Mapped[str | None] = mapped_column(sa.Text, nullable=True)
    parts_replaced: Mapped[list] = mapped_column(JSONBType, nullable=False, default=list)
    downtime_minutes: Mapped[float] = mapped_column(sa.Float, nullable=False, default=0.0)
    performed_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utcnow, server_default=sa.func.now()
    )
    next_due_at: Mapped[datetime | None] = mapped_column(sa.DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utcnow, server_default=sa.func.now()
    )

    motor = relationship("Motor", back_populates="maintenance_logs")
    work_order = relationship("WorkOrder", back_populates="maintenance_logs")
