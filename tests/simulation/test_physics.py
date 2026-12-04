"""Unit tests for the Virtual Motor Simulator physics and 9 fault/recovery scenarios."""

import random

from simulation.physics import (
    MotorPhysicsState,
    MotorSpecs,
    apply_fault_to_state,
    step_motor_physics,
)
from simulation.scenarios import ScenarioType

SAMPLE_SPECS = MotorSpecs(
    rated_power_kw=75.0,
    rated_current_a=132.0,
    rated_voltage_v=400.0,
    rated_rpm=1480,
    insulation_class="F",
)


def _fresh_state() -> MotorPhysicsState:
    return MotorPhysicsState(
        is_running=True,
        operating_mode="running",
        load_pct=70.0,
        target_load_pct=70.0,
        nominal_load_pct=70.0,
        speed_rpm=1454.0,
        stator_temp_c=68.0,
        bearing_temp_c=49.0,
        ambient_temp_c=26.0,
        cooling_efficiency=1.0,
    )


def test_first_order_thermal_equation_and_normal_operation() -> None:
    state = _fresh_state()
    old_temp = state.stator_temp_c
    sample = step_motor_physics(SAMPLE_SPECS, state, dt_seconds=5.0, rng=random.Random(1))

    expected_new_temp = old_temp + sample.heating_effect_c - sample.cooling_effect_c
    assert abs(state.stator_temp_c - expected_new_temp) < 0.01
    # Small bounded sensor noise around physical state
    assert abs(sample.temperature_c - state.stator_temp_c) <= 0.15
    # Balanced 3-phase currents under normal operation
    assert abs(sample.phase_a_current_a - sample.phase_b_current_a) <= 2.0
    assert abs(sample.phase_b_current_a - sample.phase_c_current_a) <= 2.0


def test_higher_load_increases_current_and_temperature() -> None:
    low_load = _fresh_state()
    low_load.load_pct = 40.0
    low_load.target_load_pct = 40.0

    high_load = _fresh_state()
    high_load.load_pct = 120.0
    high_load.target_load_pct = 120.0

    rng1 = random.Random(42)
    rng2 = random.Random(42)
    for _ in range(10):
        low_sample = step_motor_physics(SAMPLE_SPECS, low_load, dt_seconds=5.0, rng=rng1)
        high_sample = step_motor_physics(SAMPLE_SPECS, high_load, dt_seconds=5.0, rng=rng2)

    assert high_sample.phase_a_current_a > low_sample.phase_a_current_a
    assert high_load.stator_temp_c > low_load.stator_temp_c


def test_gradual_overload_ramps_load_current_and_heat() -> None:
    state = _fresh_state()
    apply_fault_to_state(state, ScenarioType.GRADUAL_OVERLOAD.value, severity=1.0)
    rng = random.Random(7)

    first = step_motor_physics(SAMPLE_SPECS, state, dt_seconds=5.0, rng=rng)
    for _ in range(25):
        later = step_motor_physics(SAMPLE_SPECS, state, dt_seconds=5.0, rng=rng)

    assert later.load_pct > first.load_pct > 70.0
    assert later.phase_a_current_a > first.phase_a_current_a
    assert later.temperature_c > first.temperature_c


def test_sudden_overload_mechanical_jam_drops_rpm_and_spikes_current() -> None:
    state = _fresh_state()
    apply_fault_to_state(state, "mechanical_jam", severity=1.0)
    sample = step_motor_physics(SAMPLE_SPECS, state, dt_seconds=5.0, rng=random.Random(3))

    assert sample.load_pct >= 160.0
    assert sample.rpm < SAMPLE_SPECS.rated_rpm * 0.85
    assert sample.phase_a_current_a > SAMPLE_SPECS.rated_current_a * 1.25
    assert sample.vibration_mm_s > 3.0


def test_cooling_fan_failure_and_blocked_ventilation_raise_temperature() -> None:
    normal = _fresh_state()
    fan_fail = _fresh_state()
    blocked = _fresh_state()

    apply_fault_to_state(fan_fail, ScenarioType.COOLING_FAN_FAILURE.value, severity=1.0)
    apply_fault_to_state(blocked, ScenarioType.BLOCKED_VENTILATION.value, severity=1.0)

    for _ in range(15):
        s_norm = step_motor_physics(SAMPLE_SPECS, normal, dt_seconds=5.0, rng=random.Random(10))
        s_block = step_motor_physics(SAMPLE_SPECS, blocked, dt_seconds=5.0, rng=random.Random(10))
        s_fan = step_motor_physics(SAMPLE_SPECS, fan_fail, dt_seconds=5.0, rng=random.Random(10))

    assert fan_fail.cooling_efficiency < blocked.cooling_efficiency < normal.cooling_efficiency
    assert s_fan.cooling_effect_c < s_norm.cooling_effect_c
    assert s_fan.temperature_c > s_block.temperature_c > s_norm.temperature_c


def test_bearing_degradation_increases_vibration_and_bearing_temp() -> None:
    normal = _fresh_state()
    bearing = _fresh_state()
    apply_fault_to_state(bearing, ScenarioType.BEARING_DEGRADATION.value, severity=1.0)

    for _ in range(12):
        s_norm = step_motor_physics(SAMPLE_SPECS, normal, dt_seconds=5.0, rng=random.Random(5))
        s_bear = step_motor_physics(SAMPLE_SPECS, bearing, dt_seconds=5.0, rng=random.Random(5))

    assert s_bear.vibration_mm_s > s_norm.vibration_mm_s + 3.5
    assert s_bear.bearing_temperature_c > s_norm.bearing_temperature_c + 5.0


def test_phase_imbalance_creates_unequal_phase_currents_and_extra_heat() -> None:
    normal = _fresh_state()
    imbalance = _fresh_state()
    apply_fault_to_state(imbalance, ScenarioType.PHASE_IMBALANCE.value, severity=1.0)

    for _ in range(10):
        s_norm = step_motor_physics(SAMPLE_SPECS, normal, dt_seconds=5.0, rng=random.Random(9))
        s_imb = step_motor_physics(SAMPLE_SPECS, imbalance, dt_seconds=5.0, rng=random.Random(9))

    spread = max(s_imb.phase_a_current_a, s_imb.phase_b_current_a, s_imb.phase_c_current_a) - min(
        s_imb.phase_a_current_a, s_imb.phase_b_current_a, s_imb.phase_c_current_a
    )
    assert spread > 25.0
    assert s_imb.temperature_c > s_norm.temperature_c


def test_high_ambient_reduces_cooling_effect_and_raises_temperature() -> None:
    normal = _fresh_state()
    hot = _fresh_state()
    apply_fault_to_state(hot, ScenarioType.HIGH_AMBIENT.value, severity=1.0)

    s_norm = step_motor_physics(SAMPLE_SPECS, normal, dt_seconds=5.0, rng=random.Random(11))
    s_hot = step_motor_physics(SAMPLE_SPECS, hot, dt_seconds=5.0, rng=random.Random(11))
    assert s_hot.cooling_effect_c < s_norm.cooling_effect_c

    for _ in range(20):
        step_motor_physics(SAMPLE_SPECS, normal, dt_seconds=5.0, rng=random.Random(11))
        step_motor_physics(SAMPLE_SPECS, hot, dt_seconds=5.0, rng=random.Random(11))

    assert hot.stator_temp_c > normal.stator_temp_c + 8.0


def test_virtual_repair_gradually_restores_normal_behavior() -> None:
    state = _fresh_state()
    apply_fault_to_state(state, ScenarioType.COOLING_FAN_FAILURE.value, severity=1.0)
    rng = random.Random(12)
    for _ in range(25):
        step_motor_physics(SAMPLE_SPECS, state, dt_seconds=5.0, rng=rng)

    overheated_temp = state.stator_temp_c
    assert overheated_temp > 85.0
    assert state.cooling_efficiency < 0.3

    apply_fault_to_state(state, ScenarioType.REPAIR_RECOVERY.value)
    assert state.operating_mode == "recovering"

    for _ in range(40):
        step_motor_physics(SAMPLE_SPECS, state, dt_seconds=5.0, rng=rng)

    assert state.cooling_efficiency == 1.0
    assert state.active_fault is None
    assert state.operating_mode == "running"
    assert state.stator_temp_c < overheated_temp - 10.0
