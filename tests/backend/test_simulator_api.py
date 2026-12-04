"""Integration tests for the Virtual Motor Simulator service and FastAPI endpoints."""

from collections.abc import Generator
import random
import time

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine, func, select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import get_db, get_simulation_manager
from app.db.base import Base
from app.main import create_app
from app.models import SensorReading, SimulationEvent
from app.services.simulator_service import SimulationManager


@pytest.fixture()
def sim_test_context() -> Generator[tuple[TestClient, SimulationManager, sessionmaker[Session]], None, None]:
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
    )
    # Keep a single shared connection for SQLite in-memory across threads/requests.
    connection = engine.connect()
    Base.metadata.create_all(bind=connection)

    TestingSessionLocal = sessionmaker(
        bind=connection,
        autocommit=False,
        autoflush=False,
        expire_on_commit=False,
        class_=Session,
    )
    manager = SimulationManager(
        session_factory=TestingSessionLocal,
        tick_interval_seconds=0.25,
        rng=random.Random(123),
    )

    app = create_app()
    # Disable lifespan auto-start on global postgres manager during unit tests.
    app.router.lifespan_context = lambda _: _noop_lifespan()

    def override_get_db() -> Generator[Session, None, None]:
        db = TestingSessionLocal()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_simulation_manager] = lambda: manager

    with TestClient(app) as client:
        yield client, manager, TestingSessionLocal

    connection.close()
    engine.dispose()


from contextlib import asynccontextmanager


@asynccontextmanager
async def _noop_lifespan():
    yield


def test_step_once_generates_10_readings_and_stores_them(
    sim_test_context: tuple[TestClient, SimulationManager, sessionmaker[Session]],
) -> None:
    _, manager, session_factory = sim_test_context
    readings = manager.step_once()
    assert len(readings) == 10

    with session_factory() as db:
        stored_count = db.scalar(select(func.count(SensorReading.id)))
        assert stored_count == 10


def test_simulation_start_stop_and_readings_endpoint(
    sim_test_context: tuple[TestClient, SimulationManager, sessionmaker[Session]],
) -> None:
    client, _, _ = sim_test_context

    start_resp = client.post(
        "/simulation/start",
        json={"interval_seconds": 0.2, "emit_immediate_tick": True},
    )
    assert start_resp.status_code == 200
    assert start_resp.json()["running"] is True
    assert start_resp.json()["total_ticks"] >= 1

    # Wait briefly so background loop ticks at least once more
    time.sleep(0.55)

    stop_resp = client.post("/simulation/stop")
    assert stop_resp.status_code == 200
    assert stop_resp.json()["running"] is False
    assert stop_resp.json()["total_ticks"] >= 2

    readings_resp = client.get("/motors/MTR-001/readings?limit=10")
    assert readings_resp.status_code == 200
    body = readings_resp.json()
    assert body["motor_code"] == "MTR-001"
    assert body["total_count"] >= 2
    assert body["returned_count"] >= 2

    # Also verify fetching by UUID works identically
    motor_uuid = body["motor_id"]
    uuid_resp = client.get(f"/api/v1/motors/{motor_uuid}/readings?limit=5")
    assert uuid_resp.status_code == 200
    assert uuid_resp.json()["motor_code"] == "MTR-001"


def test_fault_load_ambient_and_repair_endpoints(
    sim_test_context: tuple[TestClient, SimulationManager, sessionmaker[Session]],
) -> None:
    client, manager, session_factory = sim_test_context

    # 1. Inject cooling fan failure on MTR-001
    fault_resp = client.post(
        "/simulation/fault",
        json={"motor_id": "MTR-001", "fault_type": "cooling_fan_failure", "severity": 1.0},
    )
    assert fault_resp.status_code == 200
    affected = fault_resp.json()["affected_motors"][0]
    assert affected["motor_code"] == "MTR-001"
    assert affected["active_fault"] == "cooling_fan_failure"
    assert affected["cooling_efficiency"] < 0.3

    # 2. Set load on MTR-002
    load_resp = client.post(
        "/simulation/set-load",
        json={"motor_id": "MTR-002", "load_pct": 125.0},
    )
    assert load_resp.status_code == 200
    assert load_resp.json()["affected_motors"][0]["target_load_pct"] == 125.0

    # 3. Set plant-wide ambient temperature
    ambient_resp = client.post(
        "/simulation/set-ambient",
        json={"ambient_temp_c": 44.0},
    )
    assert ambient_resp.status_code == 200
    assert len(ambient_resp.json()["affected_motors"]) == 10
    assert all(m["ambient_temp_c"] == 44.0 for m in ambient_resp.json()["affected_motors"])

    # Step simulator and verify readings reflect injected state
    manager.step_once()
    r1 = client.get("/motors/MTR-001/readings?limit=1").json()["readings"][0]
    assert r1["ambient_temp_c"] == 44.0

    # 4. Trigger virtual repair on MTR-001
    repair_resp = client.post("/simulation/repair", json={"motor_id": "MTR-001"})
    assert repair_resp.status_code == 200
    repaired = repair_resp.json()["affected_motors"][0]
    assert repaired["operating_mode"] == "recovering"
    assert repaired["active_fault"] == "repair_recovery"

    with session_factory() as db:
        events_count = db.scalar(select(func.count(SimulationEvent.id)))
        assert events_count >= 12


def test_fault_endpoint_validates_motor_and_fault_name(
    sim_test_context: tuple[TestClient, SimulationManager, sessionmaker[Session]],
) -> None:
    client, _, _ = sim_test_context

    bad_fault = client.post(
        "/simulation/fault",
        json={"motor_id": "MTR-001", "fault_type": "unknown_magic_fault"},
    )
    assert bad_fault.status_code == 400

    bad_motor = client.post(
        "/simulation/fault",
        json={"motor_id": "MTR-999", "fault_type": "cooling_fan_failure"},
    )
    assert bad_motor.status_code == 404
