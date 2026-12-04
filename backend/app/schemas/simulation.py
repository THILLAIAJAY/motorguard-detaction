"""Pydantic request and response schemas for Virtual Motor Simulator endpoints."""

from datetime import datetime
from typing import Literal
import uuid

from pydantic import BaseModel, Field


class SimulationStartRequest(BaseModel):
    interval_seconds: float | None = Field(
        default=None,
        ge=0.2,
        le=300.0,
        description="Optional override for the reading generation interval in seconds (default: 5.0).",
    )
    emit_immediate_tick: bool = Field(
        default=True,
        description="Whether to generate the first batch of 10 readings immediately upon starting.",
    )


class FaultInjectionRequest(BaseModel):
    motor_id: str | None = Field(
        default=None,
        description="Motor UUID or motor_code (e.g. 'MTR-001'). Omit or pass 'all' to target all motors.",
    )
    fault_type: str = Field(
        ...,
        description=(
            "Scenario/fault name: normal_operation, gradual_overload, sudden_overload, "
            "cooling_fan_failure, blocked_ventilation, bearing_degradation, phase_imbalance, "
            "high_ambient, or repair_recovery."
        ),
    )
    severity: float = Field(
        default=1.0,
        ge=0.1,
        le=1.5,
        description="Fault intensity multiplier (0.1 to 1.5).",
    )


class SetLoadRequest(BaseModel):
    motor_id: str | None = Field(
        default=None,
        description="Motor UUID or motor_code (e.g. 'MTR-001'). Omit or pass 'all' to target all motors.",
    )
    load_pct: float = Field(
        ...,
        ge=0.0,
        le=180.0,
        description="Target mechanical load percentage (0% to 180%).",
    )


class SetAmbientRequest(BaseModel):
    ambient_temp_c: float = Field(
        ...,
        ge=-20.0,
        le=80.0,
        description="Surrounding ambient air temperature in °C.",
    )
    motor_id: str | None = Field(
        default=None,
        description="Optional motor UUID or motor_code. Omit to apply ambient temperature plant-wide.",
    )


class RepairRequest(BaseModel):
    motor_id: str | None = Field(
        default=None,
        description="Motor UUID or motor_code to repair. Omit to repair all faulted/degraded motors.",
    )


class AffectedMotorState(BaseModel):
    motor_id: uuid.UUID
    motor_code: str
    status: str
    operating_mode: str
    active_fault: str | None
    fault_severity: float
    load_pct: float
    target_load_pct: float
    ambient_temp_c: float
    cooling_efficiency: float
    stator_temp_c: float
    bearing_temp_c: float


class SimulationControlResponse(BaseModel):
    message: str
    running: bool
    interval_seconds: float
    total_ticks: int
    last_tick_at: datetime | None
    affected_motors: list[AffectedMotorState] = Field(default_factory=list)


class SimulationStatusResponse(BaseModel):
    running: bool
    interval_seconds: float
    total_ticks: int
    last_tick_at: datetime | None
    last_error: str | None = None
    motor_count: int
    readings_stored: int
    active_faults: dict[str, str]
    available_scenarios: list[str]
    mode: Literal["software_virtual_simulator"] = "software_virtual_simulator"
