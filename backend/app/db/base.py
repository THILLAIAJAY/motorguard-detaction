"""Import Base and all ORM models so Alembic metadata discovery sees every table."""

from app.db.base_class import Base
from app.models import (  # noqa: F401
    Alert,
    AuditLog,
    MaintenanceLog,
    ModelVersion,
    Motor,
    Prediction,
    SensorReading,
    SimulationEvent,
    SimulationScenario,
    Threshold,
    User,
    VirtualMotorState,
    WorkOrder,
)

__all__ = ["Base"]
