"""First-order thermal and electromechanical physics engine for virtual motors."""

from __future__ import annotations

from dataclasses import dataclass
import random

from simulation.scenarios import ScenarioType, resolve_scenario_type


@dataclass(frozen=True)
class MotorSpecs:
    """Static motor nameplate specifications used by the physics model."""

    rated_power_kw: float
    rated_current_a: float
    rated_voltage_v: float
    rated_rpm: int
    insulation_class: str = "F"


@dataclass
class MotorPhysicsState:
    """Mutable physical state of one virtual motor across simulation ticks."""

    is_running: bool = True
    operating_mode: str = "running"
    sim_tick: int = 0
    load_pct: float = 70.0
    target_load_pct: float = 70.0
    nominal_load_pct: float = 70.0
    speed_rpm: float = 1480.0
    stator_temp_c: float = 65.0
    bearing_temp_c: float = 48.0
    ambient_temp_c: float = 26.0
    cooling_efficiency: float = 1.0
    active_fault: str | None = None
    fault_severity: float = 0.0


@dataclass(frozen=True)
class SensorReadingSample:
    """Simulated telemetry sample produced at the end of one physics step."""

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
    heating_effect_c: float
    cooling_effect_c: float


# First-order thermal constants calibrated for dt=5s industrial motor dynamics.
STATOR_CORE_HEAT_RATE = 0.040
STATOR_COPPER_HEAT_COEFF = 0.360
STATOR_COOLING_COEFF = 0.0055

BEARING_BASE_HEAT_RATE = 0.018
BEARING_LOAD_HEAT_COEFF = 0.095
BEARING_STATOR_COUPLING = 0.0018
BEARING_COOLING_COEFF = 0.0058


def _clamp(value: float, low: float, high: float) -> float:
    return max(low, min(high, value))


def _approach(current: float, target: float, max_step: float) -> float:
    if current < target:
        return min(target, current + max_step)
    if current > target:
        return max(target, current - max_step)
    return current


def apply_fault_to_state(
    state: MotorPhysicsState,
    fault_name: str,
    severity: float = 1.0,
) -> ScenarioType:
    """Configure a motor's physical state for a requested fault or scenario."""
    scenario = resolve_scenario_type(fault_name)
    sev = _clamp(severity, 0.1, 1.5) if scenario != ScenarioType.NORMAL_OPERATION else 0.0

    if scenario == ScenarioType.NORMAL_OPERATION:
        state.active_fault = None
        state.fault_severity = 0.0
        state.cooling_efficiency = 1.0
        state.target_load_pct = state.nominal_load_pct
        state.ambient_temp_c = min(state.ambient_temp_c, 28.0)
        state.operating_mode = "running" if state.is_running else "stopped"
        return scenario

    if scenario == ScenarioType.REPAIR_RECOVERY:
        state.active_fault = ScenarioType.REPAIR_RECOVERY.value
        state.fault_severity = max(state.fault_severity, 0.6)
        state.target_load_pct = state.nominal_load_pct
        state.operating_mode = "recovering"
        return scenario

    state.active_fault = scenario.value
    state.fault_severity = sev
    state.is_running = True
    state.operating_mode = "faulted"

    if scenario == ScenarioType.GRADUAL_OVERLOAD:
        state.target_load_pct = _clamp(105.0 + 30.0 * sev, 105.0, 150.0)
    elif scenario == ScenarioType.SUDDEN_OVERLOAD:
        sudden_load = _clamp(135.0 + 35.0 * sev, 125.0, 180.0)
        state.target_load_pct = sudden_load
        state.load_pct = sudden_load
    elif scenario == ScenarioType.COOLING_FAN_FAILURE:
        state.cooling_efficiency = _clamp(1.0 - 0.80 * sev, 0.12, 0.45)
    elif scenario == ScenarioType.BLOCKED_VENTILATION:
        state.cooling_efficiency = _clamp(1.0 - 0.50 * sev, 0.35, 0.70)
    elif scenario == ScenarioType.HIGH_AMBIENT:
        state.ambient_temp_c = _clamp(36.0 + 12.0 * sev, 35.0, 55.0)

    return scenario


def step_motor_physics(
    specs: MotorSpecs,
    state: MotorPhysicsState,
    dt_seconds: float = 5.0,
    rng: random.Random | None = None,
) -> SensorReadingSample:
    """Advance one virtual motor by `dt_seconds` using a first-order thermal model.

    Stator temperature obeys:
        new_temperature = old_temperature + heating_effect - cooling_effect
    """
    if dt_seconds <= 0:
        raise ValueError("dt_seconds must be positive")

    rand = rng or random.Random()
    fault = state.active_fault
    sev = state.fault_severity

    # 1. Mechanical / load / recovery progression
    if not state.is_running:
        state.load_pct = 0.0
        state.speed_rpm = 0.0
        state.operating_mode = "stopped"
    elif fault == ScenarioType.REPAIR_RECOVERY.value:
        state.cooling_efficiency = _approach(state.cooling_efficiency, 1.0, 0.04 * dt_seconds)
        state.load_pct = _approach(state.load_pct, state.target_load_pct, 2.0 * dt_seconds)
        state.ambient_temp_c = _approach(state.ambient_temp_c, 26.0, 0.35 * dt_seconds)
        state.fault_severity = _approach(state.fault_severity, 0.0, 0.05 * dt_seconds)
        if (
            state.cooling_efficiency >= 0.99
            and state.fault_severity <= 0.01
            and abs(state.load_pct - state.target_load_pct) < 0.5
        ):
            state.active_fault = None
            state.fault_severity = 0.0
            state.operating_mode = "running"
        else:
            state.operating_mode = "recovering"
    elif fault == ScenarioType.GRADUAL_OVERLOAD.value:
        state.load_pct = _approach(state.load_pct, state.target_load_pct, 0.6 * dt_seconds)
    elif fault == ScenarioType.SUDDEN_OVERLOAD.value:
        state.load_pct = _approach(state.load_pct, state.target_load_pct, 12.0 * dt_seconds)
    else:
        state.load_pct = _approach(state.load_pct, state.target_load_pct, 2.5 * dt_seconds)

    # 2. Speed (RPM) drops with load slip; mechanical jam causes deeper slip
    if state.is_running:
        slip_coeff = 0.025
        if fault == ScenarioType.SUDDEN_OVERLOAD.value:
            slip_coeff = 0.14 * max(0.6, sev)
        slip_fraction = _clamp(slip_coeff * (state.load_pct / 100.0), 0.0, 0.55)
        state.speed_rpm = max(0.0, specs.rated_rpm * (1.0 - slip_fraction))
    else:
        state.speed_rpm = 0.0

    # 3. Electrical currents (load + friction + phase imbalance) and line voltage
    if state.is_running:
        friction_factor = (
            1.0 + 0.07 * sev if fault == ScenarioType.BEARING_DEGRADATION.value else 1.0
        )
        load_factor = state.load_pct / 100.0
        base_current = specs.rated_current_a * (0.28 + 0.72 * load_factor) * friction_factor

        if fault == ScenarioType.PHASE_IMBALANCE.value:
            imbalance = 0.20 * sev
            phase_a = base_current * (1.0 + imbalance)
            phase_b = base_current * (1.0 - 0.25 * imbalance)
            phase_c = base_current * (1.0 - 0.75 * imbalance)
            imbalance_heat_factor = 1.0 + 0.45 * sev
        else:
            phase_a = base_current
            phase_b = base_current
            phase_c = base_current
            imbalance_heat_factor = 1.0

        avg_current = (phase_a + phase_b + phase_c) / 3.0
        current_ratio = avg_current / max(specs.rated_current_a, 1e-6)
        voltage_sag = 0.015 * max(0.0, state.load_pct - 100.0)
        nominal_voltage = specs.rated_voltage_v * (1.0 - _clamp(voltage_sag / 100.0, 0.0, 0.08))
    else:
        phase_a = 0.0
        phase_b = 0.0
        phase_c = 0.0
        current_ratio = 0.0
        imbalance_heat_factor = 1.0
        nominal_voltage = specs.rated_voltage_v

    # 4. First-order stator thermal model:
    #    new_temperature = old_temperature + heating_effect - cooling_effect
    if state.is_running:
        heating_effect = dt_seconds * (
            STATOR_CORE_HEAT_RATE
            + STATOR_COPPER_HEAT_COEFF * (current_ratio**2) * imbalance_heat_factor
        )
    else:
        heating_effect = 0.0

    # High ambient temperature reduces (old_temperature - ambient_temp) and also
    # slightly degrades convective margin when air approaches hot motor frame.
    effective_cooling = state.cooling_efficiency
    if not state.is_running:
        # Natural passive convection when stopped
        effective_cooling = min(state.cooling_efficiency, 0.55)

    stator_delta_t = max(0.0, state.stator_temp_c - state.ambient_temp_c)
    cooling_effect = dt_seconds * STATOR_COOLING_COEFF * effective_cooling * stator_delta_t

    old_stator_temp = state.stator_temp_c
    state.stator_temp_c = max(
        state.ambient_temp_c - 2.0,
        old_stator_temp + heating_effect - cooling_effect,
    )

    # 5. First-order bearing thermal model
    if state.is_running:
        bearing_friction_heat = (
            0.22 * sev if fault == ScenarioType.BEARING_DEGRADATION.value else 0.0
        )
        speed_ratio = state.speed_rpm / max(specs.rated_rpm, 1)
        bearing_heating = dt_seconds * (
            BEARING_BASE_HEAT_RATE * speed_ratio
            + BEARING_LOAD_HEAT_COEFF * (state.load_pct / 100.0)
            + BEARING_STATOR_COUPLING * max(0.0, state.stator_temp_c - state.bearing_temp_c)
            + bearing_friction_heat
        )
    else:
        bearing_heating = 0.0

    bearing_delta_t = max(0.0, state.bearing_temp_c - state.ambient_temp_c)
    bearing_cooling = dt_seconds * BEARING_COOLING_COEFF * max(0.4, effective_cooling) * bearing_delta_t
    state.bearing_temp_c = max(
        state.ambient_temp_c - 2.0,
        state.bearing_temp_c + bearing_heating - bearing_cooling,
    )

    # 6. Mechanical RMS vibration driven by speed, load, and faults
    if state.is_running:
        speed_ratio = state.speed_rpm / max(specs.rated_rpm, 1)
        vibration = 0.85 * speed_ratio + 0.75 * (state.load_pct / 100.0)
        if fault == ScenarioType.BEARING_DEGRADATION.value:
            vibration += 4.8 * sev
        elif fault == ScenarioType.SUDDEN_OVERLOAD.value:
            vibration += 2.6 * sev
        elif fault == ScenarioType.PHASE_IMBALANCE.value:
            vibration += 1.2 * sev
    else:
        vibration = 0.05

    state.sim_tick += 1

    # 7. Small bounded realistic sensor measurement noise on emitted reading
    noise_temp = rand.uniform(-0.12, 0.12) if state.is_running else rand.uniform(-0.04, 0.04)
    noise_bearing = rand.uniform(-0.10, 0.10) if state.is_running else rand.uniform(-0.04, 0.04)
    noise_vib = rand.uniform(-0.05, 0.05) if state.is_running else rand.uniform(0.0, 0.02)
    noise_cur = lambda c: max(0.0, c * (1.0 + rand.uniform(-0.005, 0.005))) if c > 0 else 0.0
    noise_volt = rand.uniform(-0.8, 0.8)
    noise_rpm = rand.uniform(-2.0, 2.0) if state.is_running else 0.0

    return SensorReadingSample(
        temperature_c=round(state.stator_temp_c + noise_temp, 2),
        bearing_temperature_c=round(state.bearing_temp_c + noise_bearing, 2),
        vibration_mm_s=round(max(0.0, vibration + noise_vib), 3),
        phase_a_current_a=round(noise_cur(phase_a), 2),
        phase_b_current_a=round(noise_cur(phase_b), 2),
        phase_c_current_a=round(noise_cur(phase_c), 2),
        voltage_v=round(max(0.0, nominal_voltage + noise_volt), 2),
        rpm=round(max(0.0, state.speed_rpm + noise_rpm), 1),
        load_pct=round(state.load_pct, 2),
        ambient_temp_c=round(state.ambient_temp_c, 2),
        heating_effect_c=round(heating_effect, 4),
        cooling_effect_c=round(cooling_effect, 4),
    )
