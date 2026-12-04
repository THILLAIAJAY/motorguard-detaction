"""Virtual Motor Simulator control and fault-injection API endpoints."""

from fastapi import APIRouter, Body, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.api.deps import get_db, get_simulation_manager
from app.schemas.simulation import (
    FaultInjectionRequest,
    RepairRequest,
    SetAmbientRequest,
    SetLoadRequest,
    SimulationControlResponse,
    SimulationStartRequest,
    SimulationStatusResponse,
)
from app.services.simulator_service import MotorNotFoundError, SimulationManager

router = APIRouter(prefix="/simulation", tags=["simulation"])


@router.get("/status", response_model=SimulationStatusResponse, summary="Get simulator status")
def get_simulation_status(
    db: Session = Depends(get_db),
    manager: SimulationManager = Depends(get_simulation_manager),
) -> SimulationStatusResponse:
    """Return current simulator running state, stored reading count, and active faults."""
    return SimulationStatusResponse(**manager.get_status(db))


@router.post("/start", response_model=SimulationControlResponse, summary="Start virtual motor simulator")
async def start_simulation(
    payload: SimulationStartRequest | None = Body(default=None),
    manager: SimulationManager = Depends(get_simulation_manager),
) -> SimulationControlResponse:
    """Start periodic 5-second virtual motor telemetry generation."""
    req = payload or SimulationStartRequest()
    result = await manager.start(
        interval_seconds=req.interval_seconds,
        emit_immediate_tick=req.emit_immediate_tick,
    )
    return SimulationControlResponse(**result)


@router.post("/stop", response_model=SimulationControlResponse, summary="Stop virtual motor simulator")
async def stop_simulation(
    manager: SimulationManager = Depends(get_simulation_manager),
) -> SimulationControlResponse:
    """Stop periodic virtual motor telemetry generation."""
    result = await manager.stop()
    return SimulationControlResponse(**result)


@router.post("/fault", response_model=SimulationControlResponse, summary="Inject motor fault scenario")
def inject_fault(
    payload: FaultInjectionRequest,
    db: Session = Depends(get_db),
    manager: SimulationManager = Depends(get_simulation_manager),
) -> SimulationControlResponse:
    """Inject one of the supported fault scenarios into a motor or all motors."""
    try:
        result = manager.inject_fault(
            db=db,
            fault_type=payload.fault_type,
            motor_identifier=payload.motor_id,
            severity=payload.severity,
        )
    except MotorNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    return SimulationControlResponse(**result)


@router.post("/set-load", response_model=SimulationControlResponse, summary="Set virtual motor load")
def set_motor_load(
    payload: SetLoadRequest,
    db: Session = Depends(get_db),
    manager: SimulationManager = Depends(get_simulation_manager),
) -> SimulationControlResponse:
    """Set target mechanical load (%) for one motor or all motors."""
    try:
        result = manager.set_load(
            db=db,
            load_pct=payload.load_pct,
            motor_identifier=payload.motor_id,
        )
    except MotorNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return SimulationControlResponse(**result)


@router.post(
    "/set-ambient",
    response_model=SimulationControlResponse,
    summary="Set ambient air temperature",
)
def set_ambient_temperature(
    payload: SetAmbientRequest,
    db: Session = Depends(get_db),
    manager: SimulationManager = Depends(get_simulation_manager),
) -> SimulationControlResponse:
    """Set ambient temperature (°C) for one motor or plant-wide across all motors."""
    try:
        result = manager.set_ambient(
            db=db,
            ambient_temp_c=payload.ambient_temp_c,
            motor_identifier=payload.motor_id,
        )
    except MotorNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return SimulationControlResponse(**result)


@router.post(
    "/repair",
    response_model=SimulationControlResponse,
    summary="Perform virtual repair and begin recovery",
)
def repair_motor(
    payload: RepairRequest | None = Body(default=None),
    db: Session = Depends(get_db),
    manager: SimulationManager = Depends(get_simulation_manager),
) -> SimulationControlResponse:
    """Clear active faults and initiate gradual thermal/mechanical recovery."""
    req = payload or RepairRequest()
    try:
        result = manager.repair_motor(db=db, motor_identifier=req.motor_id)
    except MotorNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    return SimulationControlResponse(**result)
