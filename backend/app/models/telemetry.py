"""Telemetry sensor readings, ML predictions, and ML model version ORM models."""

from datetime import datetime
import uuid

import sqlalchemy as sa
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base_class import Base
from app.models.mixins import JSONBType, UUIDPrimaryKeyMixin, utcnow


class SensorReading(UUIDPrimaryKeyMixin, Base):
    """Simulated time-series telemetry captured from virtual motors."""

    __tablename__ = "sensor_readings"
    __table_args__ = (
        sa.Index("ix_sensor_readings_motor_id", "motor_id"),
        sa.Index("ix_sensor_readings_timestamp", "timestamp"),
        sa.Index("ix_sensor_readings_motor_id_timestamp", "motor_id", "timestamp"),
    )

    motor_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("motors.id", ondelete="CASCADE"),
        nullable=False,
    )
    temperature_c: Mapped[float] = mapped_column(sa.Float, nullable=False)
    bearing_temperature_c: Mapped[float] = mapped_column(sa.Float, nullable=False)
    vibration_mm_s: Mapped[float] = mapped_column(sa.Float, nullable=False)
    phase_a_current_a: Mapped[float] = mapped_column(sa.Float, nullable=False)
    phase_b_current_a: Mapped[float] = mapped_column(sa.Float, nullable=False)
    phase_c_current_a: Mapped[float] = mapped_column(sa.Float, nullable=False)
    voltage_v: Mapped[float] = mapped_column(sa.Float, nullable=False)
    rpm: Mapped[float] = mapped_column(sa.Float, nullable=False)
    load_pct: Mapped[float] = mapped_column(sa.Float, nullable=False)
    ambient_temp_c: Mapped[float] = mapped_column(sa.Float, nullable=False)
    is_simulated: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=True, server_default=sa.true()
    )
    timestamp: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=sa.func.now(),
    )

    motor = relationship("Motor", back_populates="sensor_readings")


class ModelVersion(UUIDPrimaryKeyMixin, Base):
    """Registry of trained ML overheating prediction models."""

    __tablename__ = "model_versions"
    __table_args__ = (
        sa.UniqueConstraint("model_name", "version", name="uq_model_versions_name_version"),
    )

    model_name: Mapped[str] = mapped_column(sa.String(100), nullable=False)
    version: Mapped[str] = mapped_column(sa.String(32), nullable=False)
    algorithm: Mapped[str] = mapped_column(sa.String(64), nullable=False)
    artifact_path: Mapped[str] = mapped_column(sa.String(255), nullable=False)
    metrics: Mapped[dict] = mapped_column(JSONBType, nullable=False, default=dict)
    feature_columns: Mapped[list] = mapped_column(JSONBType, nullable=False, default=list)
    is_active: Mapped[bool] = mapped_column(
        sa.Boolean, nullable=False, default=False, server_default=sa.false()
    )
    trained_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utcnow, server_default=sa.func.now()
    )
    created_at: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True), nullable=False, default=utcnow, server_default=sa.func.now()
    )

    predictions = relationship("Prediction", back_populates="model_version")


class Prediction(UUIDPrimaryKeyMixin, Base):
    """Multi-horizon (15m, 30m, 60m) thermal overheating risk predictions."""

    __tablename__ = "predictions"
    __table_args__ = (
        sa.Index("ix_predictions_motor_id", "motor_id"),
        sa.Index("ix_predictions_timestamp", "timestamp"),
        sa.Index("ix_predictions_motor_id_timestamp", "motor_id", "timestamp"),
        sa.CheckConstraint(
            "risk_level IN ('low', 'moderate', 'high', 'critical')",
            name="valid_prediction_risk_level",
        ),
    )

    motor_id: Mapped[uuid.UUID] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("motors.id", ondelete="CASCADE"),
        nullable=False,
    )
    model_version_id: Mapped[uuid.UUID | None] = mapped_column(
        sa.Uuid(as_uuid=True),
        sa.ForeignKey("model_versions.id", ondelete="SET NULL"),
        nullable=True,
    )
    prob_15m: Mapped[float] = mapped_column(sa.Float, nullable=False)
    prob_30m: Mapped[float] = mapped_column(sa.Float, nullable=False)
    prob_60m: Mapped[float] = mapped_column(sa.Float, nullable=False)
    predicted_peak_temp_c: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    time_to_threshold_min: Mapped[float | None] = mapped_column(sa.Float, nullable=True)
    risk_level: Mapped[str] = mapped_column(sa.String(16), nullable=False, default="low")
    feature_snapshot: Mapped[dict] = mapped_column(JSONBType, nullable=False, default=dict)
    timestamp: Mapped[datetime] = mapped_column(
        sa.DateTime(timezone=True),
        nullable=False,
        default=utcnow,
        server_default=sa.func.now(),
    )

    motor = relationship("Motor", back_populates="predictions")
    model_version = relationship("ModelVersion", back_populates="predictions")
    alerts = relationship("Alert", back_populates="prediction")
