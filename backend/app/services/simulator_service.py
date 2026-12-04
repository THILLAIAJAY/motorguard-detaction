"""Virtual Motor Simulator service, persistence manager, and 5-second background loop."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import logging
import random
import threading
from typing import Any
import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload, sessionmaker

from app.core.config import get_settings
from app.db.seed import INSULATION_THERMAL_LIMITS, VIRTUAL_MOTORS_SEED, seed_database
from app.db.session import SessionLocal
from app.models import (
    Motor,
    SensorReading,
    SimulationEvent,
    SimulationScenario,
    VirtualMotorState,
)
from app.models.mixins import MotorStatus
from simulation.physics import (
    MotorPhysicsState,
    MotorSpecs,
    apply_fault_to_state,
    step_motor_physics,
)
from simulation.scenarios import ScenarioType, resolve_scenario_type

logger = logging.getLogger(__name__)

_SEEDED_NOMINAL_LOADS: dict[str, float] = {
    item["motor_code"]: float(item["initial_load_pct"])
    for item in VIRTUAL_MOTORS_SEED
}


class MotorNotFoundError(LookupError):
    """Raised when a motor UUID or motor_code cannot be found."""


class SimulationManager:
    """Manages periodic 5-second virtual motor ticks and fault-injection actions."""

    def __init__(
        self,
        session_factory: sessionmaker[Session] = SessionLocal,
        tick_interval_seconds: float | None = None,
        rng: random.Random | None = None,
    ) -> None:
        settings = get_settings()
        self.session_factory = session_factory
        self.tick_interval_seconds = (
            tick_interval_seconds
            if tick_interval_seconds is not None
            else settings.SIMULATION_TICK_INTERVAL_MS / 1000.0
        )
        self._rng = rng or random.Random()
        self._state_lock = threading.RLock()
        self._lifecycle_lock: asyncio.Lock | None = None
        self._task: asyncio.Task[None] | None = None
        self._running = False
        self._total_ticks = 0
        self._last_tick_at: datetime | None = None
        self._last_error: str | None = None
        self._nominal_loads: dict[uuid.UUID, float] = {}

    @property
    def is_running(self) -> bool:
        return self._running

    @property
    def total_ticks(self) -> int:
        return self._total_ticks

    @property
    def last_tick_at(self) -> datetime | None:
        return self._last_tick_at

    @property
    def last_error(self) -> str | None:
        return self._last_error

    def _get_lifecycle_lock(self) -> asyncio.Lock:
        if self._lifecycle_lock is None:
            self._lifecycle_lock = asyncio.Lock()
        return self._lifecycle_lock

    def ensure_seeded(self, db: Session) -> dict[str, int]:
        """Populate the 10 default virtual motors if the database is empty."""
        motor_count = db.scalar(select(func.count(Motor.id))) or 0
        if motor_count == 0:
            return seed_database(db)
        return {"motors_created": 0, "states_created": 0, "thresholds_created": 0, "scenarios_created": 0}

    def _nominal_load_for(self, motor: Motor, state: VirtualMotorState) -> float:
        if motor.id in self._nominal_loads:
            return self._nominal_loads[motor.id]
        if motor.motor_code in _SEEDED_NOMINAL_LOADS:
            nominal = _SEEDED_NOMINAL_LOADS[motor.motor_code]
            if nominal <= 0.0:
                nominal = 65.0
        elif 20.0 <= state.target_load_pct <= 95.0:
            nominal = state.target_load_pct
        else:
            nominal = 70.0
        self._nominal_loads[motor.id] = nominal
        return nominal

    @staticmethod
    def _to_physics_state(
        motor: Motor,
        state: VirtualMotorState,
        nominal_load: float,
    ) -> MotorPhysicsState:
        return MotorPhysicsState(
            is_running=state.is_running,
            operating_mode=state.operating_mode,
            sim_tick=state.sim_tick,
            load_pct=state.load_pct,
            target_load_pct=state.target_load_pct,
            nominal_load_pct=nominal_load,
            speed_rpm=state.speed_rpm,
            stator_temp_c=state.stator_temp_c,
            bearing_temp_c=state.bearing_temp_c,
            ambient_temp_c=state.ambient_temp_c,
            cooling_efficiency=state.cooling_efficiency,
            active_fault=state.active_fault,
            fault_severity=state.fault_severity,
        )

    @staticmethod
    def _sync_orm_from_physics(
        motor: Motor,
        db_state: VirtualMotorState,
        phys: MotorPhysicsState,
        now: datetime,
    ) -> None:
        db_state.is_running = phys.is_running
        db_state.operating_mode = phys.operating_mode
        db_state.sim_tick = phys.sim_tick
        db_state.load_pct = round(phys.load_pct, 2)
        db_state.target_load_pct = round(phys.target_load_pct, 2)
        db_state.speed_rpm = round(phys.speed_rpm, 1)
        db_state.stator_temp_c = round(phys.stator_temp_c, 2)
        db_state.bearing_temp_c = round(phys.bearing_temp_c, 2)
        db_state.ambient_temp_c = round(phys.ambient_temp_c, 2)
        db_state.cooling_efficiency = round(phys.cooling_efficiency, 3)
        db_state.active_fault = phys.active_fault
        db_state.fault_severity = round(phys.fault_severity, 3)
        db_state.last_tick_at = now

        if not phys.is_running:
            motor.status = MotorStatus.IDLE.value
            return

        warn_temp, crit_temp, _ = INSULATION_THERMAL_LIMITS.get(
            motor.insulation_class, (125.0, 140.0, 155.0)
        )
        if phys.stator_temp_c >= crit_temp or phys.bearing_temp_c >= 95.0:
            motor.status = MotorStatus.CRITICAL.value
        elif (
            phys.stator_temp_c >= warn_temp
            or phys.bearing_temp_c >= 80.0
            or phys.active_fault is not None
        ):
            motor.status = MotorStatus.WARNING.value
        else:
            motor.status = MotorStatus.RUNNING.value

    def _ensure_motor_state(self, db: Session, motor: Motor) -> VirtualMotorState:
        if motor.virtual_state is not None:
            return motor.virtual_state
        state = VirtualMotorState(
            motor_id=motor.id,
            operating_mode="running" if motor.status != MotorStatus.IDLE.value else "stopped",
            is_running=motor.status != MotorStatus.IDLE.value,
            sim_tick=0,
            load_pct=70.0 if motor.status != MotorStatus.IDLE.value else 0.0,
            target_load_pct=70.0 if motor.status != MotorStatus.IDLE.value else 0.0,
            speed_rpm=float(motor.rated_rpm) if motor.status != MotorStatus.IDLE.value else 0.0,
            stator_temp_c=65.0 if motor.status != MotorStatus.IDLE.value else 28.0,
            bearing_temp_c=48.0 if motor.status != MotorStatus.IDLE.value else 27.0,
            ambient_temp_c=26.0,
            cooling_efficiency=1.0,
            active_fault=None,
            fault_severity=0.0,
        )
        db.add(state)
        db.flush()
        return state

    def _resolve_target_motors(
        self, db: Session, motor_identifier: str | uuid.UUID | None
    ) -> list[Motor]:
        self.ensure_seeded(db)
        query = select(Motor).options(joinedload(Motor.virtual_state)).order_by(Motor.motor_code)
        if motor_identifier is None or str(motor_identifier).strip().lower() in ("", "all"):
            motors = list(db.scalars(query).unique().all())
            if not motors:
                raise MotorNotFoundError("No virtual motors found in database")
            return motors

        ident_str = str(motor_identifier).strip()
        motor: Motor | None = None
        try:
            parsed_uuid = uuid.UUID(ident_str)
            motor = db.scalar(query.where(Motor.id == parsed_uuid))
        except ValueError:
            motor = db.scalar(query.where(func.upper(Motor.motor_code) == ident_str.upper()))

        if motor is None:
            raise MotorNotFoundError(f"Motor '{motor_identifier}' not found")
        return [motor]

    def resolve_motor(self, db: Session, motor_identifier: str | uuid.UUID) -> Motor:
        """Resolve a single motor by UUID or motor_code (e.g., 'MTR-001')."""
        return self._resolve_target_motors(db, motor_identifier)[0]

    def step_once(self, db: Session | None = None) -> list[SensorReading]:
        """Advance all virtual motors by one tick and persist SensorReading rows."""
        with self._state_lock:
            own_session = db is None
            session = self.session_factory() if own_session else db
            assert session is not None
            try:
                self.ensure_seeded(session)
                motors = list(
                    session.scalars(
                        select(Motor)
                        .options(joinedload(Motor.virtual_state))
                        .order_by(Motor.motor_code)
                    )
                    .unique()
                    .all()
                )
                now = datetime.now(timezone.utc)
                created_readings: list[SensorReading] = []

                for motor in motors:
                    db_state = self._ensure_motor_state(session, motor)
                    nominal_load = self._nominal_load_for(motor, db_state)
                    specs = MotorSpecs(
                        rated_power_kw=motor.rated_power_kw,
                        rated_current_a=motor.rated_current_a,
                        rated_voltage_v=motor.rated_voltage_v,
                        rated_rpm=motor.rated_rpm,
                        insulation_class=motor.insulation_class,
                    )
                    phys = self._to_physics_state(motor, db_state, nominal_load)
                    sample = step_motor_physics(
                        specs=specs,
                        state=phys,
                        dt_seconds=self.tick_interval_seconds,
                        rng=self._rng,
                    )
                    self._sync_orm_from_physics(motor, db_state, phys, now)
                    if phys.active_fault is None:
                        db_state.scenario_id = None

                    reading = SensorReading(
                        motor_id=motor.id,
                        temperature_c=sample.temperature_c,
                        bearing_temperature_c=sample.bearing_temperature_c,
                        vibration_mm_s=sample.vibration_mm_s,
                        phase_a_current_a=sample.phase_a_current_a,
                        phase_b_current_a=sample.phase_b_current_a,
                        phase_c_current_a=sample.phase_c_current_a,
                        voltage_v=sample.voltage_v,
                        rpm=sample.rpm,
                        load_pct=sample.load_pct,
                        ambient_temp_c=sample.ambient_temp_c,
                        is_simulated=True,
                        timestamp=now,
                    )
                    session.add(reading)
                    created_readings.append(reading)

                session.commit()
                self._total_ticks += 1
                self._last_tick_at = now
                self._last_error = None
                return created_readings
            except Exception as exc:
                session.rollback()
                self._last_error = str(exc)
                logger.exception("Simulation tick failed: %s", exc)
                raise
            finally:
                if own_session:
                    session.close()

    def _safe_tick_worker(self) -> None:
        try:
            self.step_once()
        except Exception:
            # Error already logged and stored in _last_error; keep background loop alive.
            pass

    async def _run_loop(self) -> None:
        logger.info(
            "Virtual Motor Simulator loop running (interval=%.2fs)",
            self.tick_interval_seconds,
        )
        try:
            while self._running:
                await asyncio.sleep(self.tick_interval_seconds)
                if not self._running:
                    break
                await asyncio.to_thread(self._safe_tick_worker)
        except asyncio.CancelledError:
            logger.info("Virtual Motor Simulator loop cancelled")
            raise

    async def start(
        self,
        interval_seconds: float | None = None,
        emit_immediate_tick: bool = True,
    ) -> dict[str, Any]:
        """Start the periodic background simulation loop."""
        async with self._get_lifecycle_lock():
            if interval_seconds is not None:
                self.tick_interval_seconds = interval_seconds

            if not self._running:
                self._running = True
                if emit_immediate_tick:
                    await asyncio.to_thread(self._safe_tick_worker)
                self._task = asyncio.create_task(self._run_loop(), name="virtual-motor-sim")
                message = "Virtual Motor Simulator started"
            else:
                message = "Virtual Motor Simulator is already running"

            return self._control_payload(message)

    async def stop(self) -> dict[str, Any]:
        """Stop the periodic background simulation loop cleanly."""
        async with self._get_lifecycle_lock():
            was_running = self._running
            self._running = False
            task = self._task
            self._task = None
            if task is not None:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            message = (
                "Virtual Motor Simulator stopped"
                if was_running
                else "Virtual Motor Simulator was already stopped"
            )
            return self._control_payload(message)

    def _control_payload(
        self,
        message: str,
        affected: list[dict[str, Any]] | None = None,
    ) -> dict[str, Any]:
        return {
            "message": message,
            "running": self._running,
            "interval_seconds": self.tick_interval_seconds,
            "total_ticks": self._total_ticks,
            "last_tick_at": self._last_tick_at,
            "affected_motors": affected or [],
        }

    @staticmethod
    def _serialize_affected(motor: Motor, state: VirtualMotorState) -> dict[str, Any]:
        return {
            "motor_id": motor.id,
            "motor_code": motor.motor_code,
            "status": motor.status,
            "operating_mode": state.operating_mode,
            "active_fault": state.active_fault,
            "fault_severity": state.fault_severity,
            "load_pct": state.load_pct,
            "target_load_pct": state.target_load_pct,
            "ambient_temp_c": state.ambient_temp_c,
            "cooling_efficiency": state.cooling_efficiency,
            "stator_temp_c": state.stator_temp_c,
            "bearing_temp_c": state.bearing_temp_c,
        }

    def inject_fault(
        self,
        db: Session,
        fault_type: str,
        motor_identifier: str | None = None,
        severity: float = 1.0,
    ) -> dict[str, Any]:
        """Inject one of the supported simulation fault scenarios into target motor(s)."""
        scenario_type = resolve_scenario_type(fault_type)
        with self._state_lock:
            motors = self._resolve_target_motors(db, motor_identifier)
            scenario_row = db.scalar(
                select(SimulationScenario).where(
                    SimulationScenario.fault_type == scenario_type.value
                )
            )
            now = datetime.now(timezone.utc)
            affected: list[dict[str, Any]] = []

            for motor in motors:
                db_state = self._ensure_motor_state(db, motor)
                nominal_load = self._nominal_load_for(motor, db_state)
                phys = self._to_physics_state(motor, db_state, nominal_load)
                apply_fault_to_state(phys, scenario_type.value, severity=severity)
                self._sync_orm_from_physics(motor, db_state, phys, now)
                db_state.scenario_id = scenario_row.id if scenario_row else None

                db.add(
                    SimulationEvent(
                        motor_id=motor.id,
                        scenario_id=scenario_row.id if scenario_row else None,
                        event_type="fault_injected",
                        severity="warning" if scenario_type != ScenarioType.NORMAL_OPERATION else "info",
                        payload={
                            "fault_type": scenario_type.value,
                            "severity": round(phys.fault_severity, 3),
                        },
                        timestamp=now,
                    )
                )
                affected.append(self._serialize_affected(motor, db_state))

            db.commit()
            return self._control_payload(
                f"Applied scenario '{scenario_type.value}' to {len(affected)} motor(s)",
                affected,
            )

    def set_load(
        self,
        db: Session,
        load_pct: float,
        motor_identifier: str | None = None,
    ) -> dict[str, Any]:
        """Set target mechanical load (%) for target motor(s)."""
        with self._state_lock:
            motors = self._resolve_target_motors(db, motor_identifier)
            now = datetime.now(timezone.utc)
            affected: list[dict[str, Any]] = []

            for motor in motors:
                db_state = self._ensure_motor_state(db, motor)
                old_target = db_state.target_load_pct
                db_state.target_load_pct = float(load_pct)
                if load_pct > 0.0:
                    db_state.is_running = True
                    if db_state.operating_mode == "stopped":
                        db_state.operating_mode = "running"
                else:
                    db_state.is_running = False
                    db_state.operating_mode = "stopped"

                if 20.0 <= load_pct <= 95.0:
                    self._nominal_loads[motor.id] = float(load_pct)

                db.add(
                    SimulationEvent(
                        motor_id=motor.id,
                        scenario_id=db_state.scenario_id,
                        event_type="load_changed",
                        severity="warning" if load_pct > 100.0 else "info",
                        payload={"previous_load_pct": old_target, "target_load_pct": load_pct},
                        timestamp=now,
                    )
                )
                affected.append(self._serialize_affected(motor, db_state))

            db.commit()
            return self._control_payload(
                f"Updated target load to {load_pct:.1f}% for {len(affected)} motor(s)",
                affected,
            )

    def set_ambient(
        self,
        db: Session,
        ambient_temp_c: float,
        motor_identifier: str | None = None,
    ) -> dict[str, Any]:
        """Set ambient temperature (°C) for target motor(s) or plant-wide."""
        with self._state_lock:
            motors = self._resolve_target_motors(db, motor_identifier)
            now = datetime.now(timezone.utc)
            affected: list[dict[str, Any]] = []

            for motor in motors:
                db_state = self._ensure_motor_state(db, motor)
                old_ambient = db_state.ambient_temp_c
                db_state.ambient_temp_c = float(ambient_temp_c)
                if ambient_temp_c >= 35.0 and db_state.active_fault is None:
                    db_state.active_fault = ScenarioType.HIGH_AMBIENT.value
                    db_state.fault_severity = min(1.5, max(0.5, (ambient_temp_c - 30.0) / 15.0))
                    db_state.operating_mode = "faulted"
                elif ambient_temp_c < 35.0 and db_state.active_fault == ScenarioType.HIGH_AMBIENT.value:
                    db_state.active_fault = None
                    db_state.fault_severity = 0.0
                    db_state.operating_mode = "running" if db_state.is_running else "stopped"

                db.add(
                    SimulationEvent(
                        motor_id=motor.id,
                        scenario_id=db_state.scenario_id,
                        event_type="ambient_changed",
                        severity="warning" if ambient_temp_c >= 35.0 else "info",
                        payload={"previous_ambient_c": old_ambient, "ambient_temp_c": ambient_temp_c},
                        timestamp=now,
                    )
                )
                affected.append(self._serialize_affected(motor, db_state))

            db.commit()
            return self._control_payload(
                f"Updated ambient temperature to {ambient_temp_c:.1f}°C for {len(affected)} motor(s)",
                affected,
            )

    def repair_motor(
        self,
        db: Session,
        motor_identifier: str | None = None,
    ) -> dict[str, Any]:
        """Trigger virtual repair so motor(s) gradually recover toward normal operation."""
        with self._state_lock:
            motors = self._resolve_target_motors(db, motor_identifier)
            recovery_scenario = db.scalar(
                select(SimulationScenario).where(
                    SimulationScenario.fault_type == ScenarioType.REPAIR_RECOVERY.value
                )
            )
            now = datetime.now(timezone.utc)
            affected: list[dict[str, Any]] = []

            for motor in motors:
                db_state = self._ensure_motor_state(db, motor)
                if motor_identifier is None and db_state.active_fault is None and db_state.cooling_efficiency >= 0.99:
                    continue

                previous_fault = db_state.active_fault
                nominal_load = self._nominal_load_for(motor, db_state)
                phys = self._to_physics_state(motor, db_state, nominal_load)
                phys.is_running = True
                apply_fault_to_state(phys, ScenarioType.REPAIR_RECOVERY.value, severity=1.0)
                self._sync_orm_from_physics(motor, db_state, phys, now)
                db_state.scenario_id = recovery_scenario.id if recovery_scenario else None

                db.add(
                    SimulationEvent(
                        motor_id=motor.id,
                        scenario_id=recovery_scenario.id if recovery_scenario else None,
                        event_type="virtual_repair",
                        severity="info",
                        payload={"previous_fault": previous_fault, "recovery_started": True},
                        timestamp=now,
                    )
                )
                affected.append(self._serialize_affected(motor, db_state))

            db.commit()
            return self._control_payload(
                f"Started virtual repair recovery for {len(affected)} motor(s)",
                affected,
            )

    def get_status(self, db: Session) -> dict[str, Any]:
        """Return simulator status, total readings stored, and active motor faults."""
        motors = list(
            db.scalars(
                select(Motor).options(joinedload(Motor.virtual_state)).order_by(Motor.motor_code)
            )
            .unique()
            .all()
        )
        readings_count = db.scalar(select(func.count(SensorReading.id))) or 0
        active_faults = {
            m.motor_code: m.virtual_state.active_fault
            for m in motors
            if m.virtual_state is not None and m.virtual_state.active_fault is not None
        }
        return {
            "running": self._running,
            "interval_seconds": self.tick_interval_seconds,
            "total_ticks": self._total_ticks,
            "last_tick_at": self._last_tick_at,
            "last_error": self._last_error,
            "motor_count": len(motors),
            "readings_stored": int(readings_count),
            "active_faults": active_faults,
            "available_scenarios": [s.value for s in ScenarioType],
            "mode": "software_virtual_simulator",
        }


simulation_manager = SimulationManager()
