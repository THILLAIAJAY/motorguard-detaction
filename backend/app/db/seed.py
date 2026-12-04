"""Idempotent seed data for 10 virtual industrial motors, states, thresholds, and scenarios."""

from __future__ import annotations

import logging
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models import (
    Motor,
    SimulationScenario,
    Threshold,
    VirtualMotorState,
)
from app.models.mixins import CriticalityLevel, InsulationClass, MotorStatus

logger = logging.getLogger(__name__)

# Thermal limits aligned with NEMA/IEC insulation classes (stator winding °C).
INSULATION_THERMAL_LIMITS: dict[str, tuple[float, float, float]] = {
    InsulationClass.A.value: (85.0, 95.0, 105.0),
    InsulationClass.B.value: (105.0, 120.0, 130.0),
    InsulationClass.F.value: (125.0, 140.0, 155.0),
    InsulationClass.H.value: (145.0, 165.0, 180.0),
}

VIRTUAL_MOTORS_SEED: list[dict[str, Any]] = [
    {
        "motor_code": "MTR-001",
        "name": "Primary Cooling Tower Fan Drive",
        "location": "Cooling Tower Bay 1",
        "zone": "Utilities",
        "manufacturer": "ABB",
        "model_number": "M3BP-250SMA",
        "serial_number": "SIM-ABB-2026-001",
        "rated_power_kw": 75.0,
        "rated_current_a": 132.0,
        "rated_voltage_v": 400.0,
        "rated_rpm": 1480,
        "insulation_class": InsulationClass.F.value,
        "criticality": CriticalityLevel.CRITICAL.value,
        "status": MotorStatus.RUNNING.value,
        "initial_load_pct": 72.0,
        "initial_stator_temp_c": 68.5,
        "initial_bearing_temp_c": 49.0,
    },
    {
        "motor_code": "MTR-002",
        "name": "Main Air Compressor Drive",
        "location": "Compressor House A",
        "zone": "Utilities",
        "manufacturer": "Siemens",
        "model_number": "1LE1-315S",
        "serial_number": "SIM-SIE-2026-002",
        "rated_power_kw": 160.0,
        "rated_current_a": 274.0,
        "rated_voltage_v": 400.0,
        "rated_rpm": 2970,
        "insulation_class": InsulationClass.F.value,
        "criticality": CriticalityLevel.CRITICAL.value,
        "status": MotorStatus.RUNNING.value,
        "initial_load_pct": 81.0,
        "initial_stator_temp_c": 76.0,
        "initial_bearing_temp_c": 54.0,
    },
    {
        "motor_code": "MTR-003",
        "name": "Boiler Feedwater Pump A",
        "location": "Steam Plant North",
        "zone": "Thermal",
        "manufacturer": "WEG",
        "model_number": "W22-280S",
        "serial_number": "SIM-WEG-2026-003",
        "rated_power_kw": 110.0,
        "rated_current_a": 156.0,
        "rated_voltage_v": 480.0,
        "rated_rpm": 2960,
        "insulation_class": InsulationClass.H.value,
        "criticality": CriticalityLevel.CRITICAL.value,
        "status": MotorStatus.RUNNING.value,
        "initial_load_pct": 78.0,
        "initial_stator_temp_c": 82.0,
        "initial_bearing_temp_c": 57.5,
    },
    {
        "motor_code": "MTR-004",
        "name": "Kiln Induced Draft Blower",
        "location": "Kiln Line 2",
        "zone": "Process",
        "manufacturer": "ABB",
        "model_number": "M3BP-355MLA",
        "serial_number": "SIM-ABB-2026-004",
        "rated_power_kw": 250.0,
        "rated_current_a": 252.0,
        "rated_voltage_v": 690.0,
        "rated_rpm": 1488,
        "insulation_class": InsulationClass.H.value,
        "criticality": CriticalityLevel.HIGH.value,
        "status": MotorStatus.RUNNING.value,
        "initial_load_pct": 85.0,
        "initial_stator_temp_c": 88.0,
        "initial_bearing_temp_c": 61.0,
    },
    {
        "motor_code": "MTR-005",
        "name": "Raw Material Conveyor Drive",
        "location": "Conveyor Gallery B",
        "zone": "Material Handling",
        "manufacturer": "SEW-Eurodrive",
        "model_number": "DRN180L4",
        "serial_number": "SIM-SEW-2026-005",
        "rated_power_kw": 22.0,
        "rated_current_a": 41.5,
        "rated_voltage_v": 400.0,
        "rated_rpm": 1470,
        "insulation_class": InsulationClass.F.value,
        "criticality": CriticalityLevel.MEDIUM.value,
        "status": MotorStatus.RUNNING.value,
        "initial_load_pct": 64.0,
        "initial_stator_temp_c": 59.0,
        "initial_bearing_temp_c": 44.0,
    },
    {
        "motor_code": "MTR-006",
        "name": "Chilled Water Circulation Pump",
        "location": "HVAC Chiller Room",
        "zone": "Utilities",
        "manufacturer": "Grundfos",
        "model_number": "MG180M2",
        "serial_number": "SIM-GRU-2026-006",
        "rated_power_kw": 45.0,
        "rated_current_a": 80.0,
        "rated_voltage_v": 400.0,
        "rated_rpm": 1480,
        "insulation_class": InsulationClass.F.value,
        "criticality": CriticalityLevel.HIGH.value,
        "status": MotorStatus.RUNNING.value,
        "initial_load_pct": 69.0,
        "initial_stator_temp_c": 63.0,
        "initial_bearing_temp_c": 47.0,
    },
    {
        "motor_code": "MTR-007",
        "name": "Hydraulic Press Power Unit",
        "location": "Forming Bay 3",
        "zone": "Production",
        "manufacturer": "Baldor",
        "model_number": "EM4314T",
        "serial_number": "SIM-BAL-2026-007",
        "rated_power_kw": 55.0,
        "rated_current_a": 78.0,
        "rated_voltage_v": 480.0,
        "rated_rpm": 1775,
        "insulation_class": InsulationClass.F.value,
        "criticality": CriticalityLevel.HIGH.value,
        "status": MotorStatus.RUNNING.value,
        "initial_load_pct": 74.0,
        "initial_stator_temp_c": 71.0,
        "initial_bearing_temp_c": 51.5,
    },
    {
        "motor_code": "MTR-008",
        "name": "Extruder Main Screw Drive",
        "location": "Extrusion Line 1",
        "zone": "Production",
        "manufacturer": "Siemens",
        "model_number": "1LE1-225M",
        "serial_number": "SIM-SIE-2026-008",
        "rated_power_kw": 90.0,
        "rated_current_a": 158.0,
        "rated_voltage_v": 400.0,
        "rated_rpm": 985,
        "insulation_class": InsulationClass.H.value,
        "criticality": CriticalityLevel.CRITICAL.value,
        "status": MotorStatus.RUNNING.value,
        "initial_load_pct": 79.0,
        "initial_stator_temp_c": 79.5,
        "initial_bearing_temp_c": 55.0,
    },
    {
        "motor_code": "MTR-009",
        "name": "Packaging Line Indexing Drive",
        "location": "Packaging Hall East",
        "zone": "Packaging",
        "manufacturer": "Nidec",
        "model_number": "LSES160M",
        "serial_number": "SIM-NID-2026-009",
        "rated_power_kw": 15.0,
        "rated_current_a": 28.5,
        "rated_voltage_v": 400.0,
        "rated_rpm": 1465,
        "insulation_class": InsulationClass.B.value,
        "criticality": CriticalityLevel.LOW.value,
        "status": MotorStatus.RUNNING.value,
        "initial_load_pct": 52.0,
        "initial_stator_temp_c": 52.0,
        "initial_bearing_temp_c": 39.5,
    },
    {
        "motor_code": "MTR-010",
        "name": "Effluent Lift Station Pump",
        "location": "Wastewater Treatment Pit",
        "zone": "Environmental",
        "manufacturer": "WEG",
        "model_number": "W22-200L",
        "serial_number": "SIM-WEG-2026-010",
        "rated_power_kw": 37.0,
        "rated_current_a": 66.0,
        "rated_voltage_v": 400.0,
        "rated_rpm": 1475,
        "insulation_class": InsulationClass.F.value,
        "criticality": CriticalityLevel.MEDIUM.value,
        "status": MotorStatus.IDLE.value,
        "initial_load_pct": 0.0,
        "initial_stator_temp_c": 29.0,
        "initial_bearing_temp_c": 27.5,
    },
]

DEFAULT_SCENARIOS_SEED: list[dict[str, Any]] = [
    {
        "name": "Normal Steady-State Operation",
        "description": "Baseline nominal load and healthy cooling airflow across virtual motors.",
        "fault_type": "normal_operation",
        "parameters": {"load_multiplier": 1.0, "cooling_efficiency": 1.0, "ambient_delta_c": 0.0},
        "duration_seconds": None,
    },
    {
        "name": "Gradual Overload",
        "description": "Progressive torque/load climb above 100% rated capacity causing I^2*R heating.",
        "fault_type": "gradual_overload",
        "parameters": {"target_load_pct": 135.0, "ramp_pct_per_sec": 0.6},
        "duration_seconds": 600,
    },
    {
        "name": "Sudden Overload / Mechanical Jam",
        "description": "Abrupt shaft jam spiking load and current while sharply reducing RPM.",
        "fault_type": "sudden_overload",
        "parameters": {"target_load_pct": 170.0, "slip_coeff": 0.14},
        "duration_seconds": 300,
    },
    {
        "name": "Cooling Fan Failure",
        "description": "Simulates failed cooling fan causing rapid stator winding heat accumulation.",
        "fault_type": "cooling_fan_failure",
        "parameters": {"cooling_efficiency": 0.20},
        "duration_seconds": 600,
    },
    {
        "name": "Blocked Ventilation / Dusty Filter",
        "description": "Partial intake blockage restricting airflow and raising equilibrium temperature.",
        "fault_type": "blocked_ventilation",
        "parameters": {"cooling_efficiency": 0.50},
        "duration_seconds": 720,
    },
    {
        "name": "Bearing Degradation",
        "description": "Simulates lubrication wear elevating bearing temperature and RMS vibration.",
        "fault_type": "bearing_degradation",
        "parameters": {"bearing_heat_gain": 0.22, "vibration_add_mm_s": 4.8},
        "duration_seconds": 720,
    },
    {
        "name": "Three-Phase Current Imbalance",
        "description": "Unequal A/B/C phase currents inducing negative-sequence stator heating.",
        "fault_type": "phase_imbalance",
        "parameters": {"imbalance_ratio": 0.20, "heating_multiplier": 1.45},
        "duration_seconds": 420,
    },
    {
        "name": "High Ambient Temperature",
        "description": "Elevated ambient plant air temperature reducing convective cooling margin.",
        "fault_type": "high_ambient",
        "parameters": {"ambient_temp_c": 48.0},
        "duration_seconds": 900,
    },
    {
        "name": "Recovery After Virtual Repair",
        "description": "Clears active fault and gradually restores cooling, load, vibration, and thermal equilibrium.",
        "fault_type": "repair_recovery",
        "parameters": {"target_ambient_c": 26.0, "cooling_efficiency": 1.0},
        "duration_seconds": 300,
    },
]


def _default_thresholds_for_motor(motor: Motor) -> list[Threshold]:
    warn_c, crit_c, trip_c = INSULATION_THERMAL_LIMITS.get(
        motor.insulation_class, (125.0, 140.0, 155.0)
    )
    return [
        Threshold(
            motor_id=motor.id,
            metric_name="temperature_c",
            warning_value=warn_c,
            critical_value=crit_c,
            trip_value=trip_c,
            hysteresis_value=3.0,
            duration_seconds=5,
            auto_interlock_enabled=True,
        ),
        Threshold(
            motor_id=motor.id,
            metric_name="bearing_temperature_c",
            warning_value=80.0,
            critical_value=95.0,
            trip_value=105.0,
            hysteresis_value=2.0,
            duration_seconds=5,
            auto_interlock_enabled=True,
        ),
        Threshold(
            motor_id=motor.id,
            metric_name="vibration_mm_s",
            warning_value=4.5,
            critical_value=7.1,
            trip_value=11.2,
            hysteresis_value=0.5,
            duration_seconds=5,
            auto_interlock_enabled=False,
        ),
    ]


def seed_database(db: Session) -> dict[str, int]:
    """Seed 10 virtual motors, initial simulation states, thresholds, and scenarios."""
    counts = {"motors_created": 0, "states_created": 0, "thresholds_created": 0, "scenarios_created": 0}

    existing_scenarios = set(db.scalars(select(SimulationScenario.name)).all())
    for scenario_data in DEFAULT_SCENARIOS_SEED:
        if scenario_data["name"] not in existing_scenarios:
            db.add(SimulationScenario(**scenario_data))
            counts["scenarios_created"] += 1

    existing_motors = {
        motor.motor_code: motor for motor in db.scalars(select(Motor)).all()
    }

    for spec in VIRTUAL_MOTORS_SEED:
        motor = existing_motors.get(spec["motor_code"])
        if motor is None:
            motor = Motor(
                motor_code=spec["motor_code"],
                name=spec["name"],
                location=spec["location"],
                zone=spec["zone"],
                manufacturer=spec["manufacturer"],
                model_number=spec["model_number"],
                serial_number=spec["serial_number"],
                rated_power_kw=spec["rated_power_kw"],
                rated_current_a=spec["rated_current_a"],
                rated_voltage_v=spec["rated_voltage_v"],
                rated_rpm=spec["rated_rpm"],
                insulation_class=spec["insulation_class"],
                criticality=spec["criticality"],
                status=spec["status"],
                is_simulated=True,
            )
            db.add(motor)
            db.flush()
            counts["motors_created"] += 1

        existing_state = db.scalar(
            select(VirtualMotorState).where(VirtualMotorState.motor_id == motor.id)
        )
        if existing_state is None:
            is_running = spec["status"] != MotorStatus.IDLE.value
            db.add(
                VirtualMotorState(
                    motor_id=motor.id,
                    operating_mode="running" if is_running else "stopped",
                    is_running=is_running,
                    sim_tick=0,
                    load_pct=spec["initial_load_pct"],
                    target_load_pct=spec["initial_load_pct"],
                    speed_rpm=float(spec["rated_rpm"]) if is_running else 0.0,
                    stator_temp_c=spec["initial_stator_temp_c"],
                    bearing_temp_c=spec["initial_bearing_temp_c"],
                    ambient_temp_c=26.0,
                    cooling_efficiency=1.0,
                    active_fault=None,
                    fault_severity=0.0,
                )
            )
            counts["states_created"] += 1

        has_thresholds = db.scalar(
            select(Threshold.id).where(Threshold.motor_id == motor.id).limit(1)
        )
        if has_thresholds is None:
            for threshold in _default_thresholds_for_motor(motor):
                db.add(threshold)
                counts["thresholds_created"] += 1

    db.commit()
    return counts


def main() -> None:
    """CLI entrypoint: python -m app.db.seed"""
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    with SessionLocal() as db:
        result = seed_database(db)
        logger.info("Seed completed: %s", result)


if __name__ == "__main__":
    main()
