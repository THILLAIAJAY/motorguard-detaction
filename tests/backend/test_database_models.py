"""Schema metadata, index, and seed data tests for the PostgreSQL database layer."""

from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from app.db.base import Base
from app.db.seed import VIRTUAL_MOTORS_SEED, seed_database
from app.models import Motor, SimulationScenario, Threshold, VirtualMotorState

EXPECTED_TABLES = {
    "users",
    "motors",
    "virtual_motor_state",
    "sensor_readings",
    "thresholds",
    "alerts",
    "predictions",
    "work_orders",
    "maintenance_logs",
    "simulation_scenarios",
    "simulation_events",
    "model_versions",
    "audit_logs",
}


def test_all_expected_tables_registered() -> None:
    assert EXPECTED_TABLES.issubset(set(Base.metadata.tables.keys()))


def test_required_columns_present() -> None:
    motors_cols = set(Base.metadata.tables["motors"].columns.keys())
    assert {
        "rated_power_kw",
        "rated_current_a",
        "rated_voltage_v",
        "rated_rpm",
        "insulation_class",
        "criticality",
    }.issubset(motors_cols)

    readings_cols = set(Base.metadata.tables["sensor_readings"].columns.keys())
    assert {
        "motor_id",
        "temperature_c",
        "bearing_temperature_c",
        "vibration_mm_s",
        "phase_a_current_a",
        "phase_b_current_a",
        "phase_c_current_a",
        "voltage_v",
        "rpm",
        "load_pct",
        "ambient_temp_c",
        "timestamp",
    }.issubset(readings_cols)

    alerts_cols = set(Base.metadata.tables["alerts"].columns.keys())
    assert {
        "motor_id",
        "severity",
        "alert_type",
        "message",
        "status",
        "probability",
        "recommended_action",
        "timestamp",
    }.issubset(alerts_cols)

    predictions_cols = set(Base.metadata.tables["predictions"].columns.keys())
    assert {"motor_id", "prob_15m", "prob_30m", "prob_60m", "timestamp"}.issubset(predictions_cols)

    work_orders_cols = set(Base.metadata.tables["work_orders"].columns.keys())
    assert {
        "motor_id",
        "status",
        "assignee_id",
        "root_cause",
        "corrective_action",
        "downtime_minutes",
    }.issubset(work_orders_cols)


def test_required_indexes_exist() -> None:
    readings_indexes = {idx.name for idx in Base.metadata.tables["sensor_readings"].indexes}
    assert "ix_sensor_readings_motor_id" in readings_indexes
    assert "ix_sensor_readings_timestamp" in readings_indexes
    assert "ix_sensor_readings_motor_id_timestamp" in readings_indexes

    alerts_indexes = {idx.name for idx in Base.metadata.tables["alerts"].indexes}
    assert "ix_alerts_motor_id" in alerts_indexes
    assert "ix_alerts_severity" in alerts_indexes
    assert "ix_alerts_status" in alerts_indexes
    assert "ix_alerts_timestamp" in alerts_indexes


def test_seed_database_creates_10_virtual_motors_idempotently() -> None:
    assert len(VIRTUAL_MOTORS_SEED) == 10

    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    with Session(engine) as db:
        first = seed_database(db)
        assert first["motors_created"] == 10
        assert first["states_created"] == 10

        second = seed_database(db)
        assert second["motors_created"] == 0
        assert second["states_created"] == 0

        motors = db.scalars(select(Motor)).all()
        states = db.scalars(select(VirtualMotorState)).all()
        thresholds = db.scalars(select(Threshold)).all()
        scenarios = db.scalars(select(SimulationScenario)).all()

        assert len(motors) == 10
        assert len(states) == 10
        assert len(thresholds) == 30
        assert len(scenarios) == 9
