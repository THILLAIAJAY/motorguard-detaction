"""Pydantic response schemas for motors and simulated sensor readings."""

from datetime import datetime
import uuid

from pydantic import BaseModel, ConfigDict


class SensorReadingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    motor_id: uuid.UUID
    temperature_c: float
    bearing_temperature_c: float
    vibration_mm_s: float
    phase_a_current_a: float
    phase_b_current_a: float
    phase_c_current_a: float
    voltage_v: float
    rpm: float
    load_pct: float
    ambient_temp_c: float
    is_simulated: bool
    timestamp: datetime


class VirtualMotorStateOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    operating_mode: str
    is_running: bool
    sim_tick: int
    load_pct: float
    target_load_pct: float
    speed_rpm: float
    stator_temp_c: float
    bearing_temp_c: float
    ambient_temp_c: float
    cooling_efficiency: float
    active_fault: str | None
    fault_severity: float
    last_tick_at: datetime


class MotorSummaryOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    motor_code: str
    name: str
    location: str
    zone: str
    rated_power_kw: float
    rated_current_a: float
    rated_voltage_v: float
    rated_rpm: int
    insulation_class: str
    criticality: str
    status: str
    is_simulated: bool
    virtual_state: VirtualMotorStateOut | None = None


class MotorReadingsResponse(BaseModel):
    motor_id: uuid.UUID
    motor_code: str
    motor_name: str
    status: str
    total_count: int
    returned_count: int
    readings: list[SensorReadingOut]
