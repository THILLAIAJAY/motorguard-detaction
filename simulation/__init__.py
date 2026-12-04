"""Virtual Motor Simulator package."""

from simulation.physics import (
    MotorPhysicsState,
    MotorSpecs,
    SensorReadingSample,
    apply_fault_to_state,
    step_motor_physics,
)
from simulation.scenarios import (
    SCENARIO_CATALOG,
    ScenarioDefinition,
    ScenarioType,
    resolve_scenario_type,
)

__all__ = [
    "MotorPhysicsState",
    "MotorSpecs",
    "SCENARIO_CATALOG",
    "ScenarioDefinition",
    "ScenarioType",
    "SensorReadingSample",
    "apply_fault_to_state",
    "resolve_scenario_type",
    "step_motor_physics",
]
