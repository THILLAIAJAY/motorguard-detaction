"""Canonical simulation scenario definitions and alias resolution."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum


class ScenarioType(StrEnum):
    NORMAL_OPERATION = "normal_operation"
    GRADUAL_OVERLOAD = "gradual_overload"
    SUDDEN_OVERLOAD = "sudden_overload"
    COOLING_FAN_FAILURE = "cooling_fan_failure"
    BLOCKED_VENTILATION = "blocked_ventilation"
    BEARING_DEGRADATION = "bearing_degradation"
    PHASE_IMBALANCE = "phase_imbalance"
    HIGH_AMBIENT = "high_ambient"
    REPAIR_RECOVERY = "repair_recovery"


SCENARIO_ALIASES: dict[str, ScenarioType] = {
    "normal": ScenarioType.NORMAL_OPERATION,
    "normal_operation": ScenarioType.NORMAL_OPERATION,
    "gradual_overload": ScenarioType.GRADUAL_OVERLOAD,
    "sudden_overload": ScenarioType.SUDDEN_OVERLOAD,
    "mechanical_jam": ScenarioType.SUDDEN_OVERLOAD,
    "jam": ScenarioType.SUDDEN_OVERLOAD,
    "cooling_fan_failure": ScenarioType.COOLING_FAN_FAILURE,
    "fan_failure": ScenarioType.COOLING_FAN_FAILURE,
    "blocked_ventilation": ScenarioType.BLOCKED_VENTILATION,
    "dusty_filter": ScenarioType.BLOCKED_VENTILATION,
    "bearing_degradation": ScenarioType.BEARING_DEGRADATION,
    "bearing_friction": ScenarioType.BEARING_DEGRADATION,
    "phase_imbalance": ScenarioType.PHASE_IMBALANCE,
    "phase_current_imbalance": ScenarioType.PHASE_IMBALANCE,
    "high_ambient": ScenarioType.HIGH_AMBIENT,
    "high_ambient_temperature": ScenarioType.HIGH_AMBIENT,
    "repair_recovery": ScenarioType.REPAIR_RECOVERY,
    "recovery": ScenarioType.REPAIR_RECOVERY,
    "repair": ScenarioType.REPAIR_RECOVERY,
}


@dataclass(frozen=True)
class ScenarioDefinition:
    """Metadata describing a supported virtual motor scenario."""

    scenario_type: ScenarioType
    label: str
    description: str
    default_severity: float = 1.0


SCENARIO_CATALOG: dict[ScenarioType, ScenarioDefinition] = {
    ScenarioType.NORMAL_OPERATION: ScenarioDefinition(
        scenario_type=ScenarioType.NORMAL_OPERATION,
        label="Normal Operation",
        description="Healthy rated operation with balanced 3-phase currents and full cooling.",
        default_severity=0.0,
    ),
    ScenarioType.GRADUAL_OVERLOAD: ScenarioDefinition(
        scenario_type=ScenarioType.GRADUAL_OVERLOAD,
        label="Gradual Overload",
        description="Progressive load ramp above 100% causing steady I^2*R current and thermal rise.",
    ),
    ScenarioType.SUDDEN_OVERLOAD: ScenarioDefinition(
        scenario_type=ScenarioType.SUDDEN_OVERLOAD,
        label="Sudden Overload / Mechanical Jam",
        description="Abrupt mechanical jam spiking load/current, dropping RPM, and surging heat.",
    ),
    ScenarioType.COOLING_FAN_FAILURE: ScenarioDefinition(
        scenario_type=ScenarioType.COOLING_FAN_FAILURE,
        label="Cooling-Fan Failure",
        description="Severe loss of forced convection cooling causing rapid winding temperature climb.",
    ),
    ScenarioType.BLOCKED_VENTILATION: ScenarioDefinition(
        scenario_type=ScenarioType.BLOCKED_VENTILATION,
        label="Blocked Ventilation / Dusty Filter",
        description="Partial airflow restriction reducing cooling efficiency and raising steady-state temperature.",
    ),
    ScenarioType.BEARING_DEGRADATION: ScenarioDefinition(
        scenario_type=ScenarioType.BEARING_DEGRADATION,
        label="Bearing Degradation",
        description="Increased bearing friction elevating bearing temperature and RMS vibration.",
    ),
    ScenarioType.PHASE_IMBALANCE: ScenarioDefinition(
        scenario_type=ScenarioType.PHASE_IMBALANCE,
        label="Phase-Current Imbalance",
        description="Unequal 3-phase currents inducing negative-sequence stator heating and torque ripple.",
    ),
    ScenarioType.HIGH_AMBIENT: ScenarioDefinition(
        scenario_type=ScenarioType.HIGH_AMBIENT,
        label="High Ambient Temperature",
        description="Elevated surrounding air temperature reducing heat dissipation delta-T.",
    ),
    ScenarioType.REPAIR_RECOVERY: ScenarioDefinition(
        scenario_type=ScenarioType.REPAIR_RECOVERY,
        label="Recovery After Virtual Repair",
        description="Fault cleared; cooling, load, vibration, and temperatures gradually return to normal.",
    ),
}


def resolve_scenario_type(name: str) -> ScenarioType:
    """Normalize a scenario/fault name or alias into a canonical ScenarioType."""
    normalized = name.strip().lower().replace("-", "_").replace(" ", "_")
    if normalized not in SCENARIO_ALIASES:
        supported = ", ".join(s.value for s in ScenarioType)
        raise ValueError(f"Unsupported scenario '{name}'. Supported scenarios: {supported}")
    return SCENARIO_ALIASES[normalized]
