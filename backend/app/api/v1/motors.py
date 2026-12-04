"""Motor fleet and simulated sensor reading endpoints."""

from typing import Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_db, get_simulation_manager
from app.models import Motor, SensorReading
from app.schemas.motor import MotorReadingsResponse, MotorSummaryOut, SensorReadingOut
from app.services.simulator_service import MotorNotFoundError, SimulationManager

router = APIRouter(prefix="/motors", tags=["motors"])


@router.get("", response_model=list[MotorSummaryOut], summary="List virtual motors")
def list_motors(
    db: Session = Depends(get_db),
    manager: SimulationManager = Depends(get_simulation_manager),
) -> list[MotorSummaryOut]:
    """Return all virtual motors along with their latest simulation state."""
    manager.ensure_seeded(db)
    motors = list(
        db.scalars(
            select(Motor).options(joinedload(Motor.virtual_state)).order_by(Motor.motor_code)
        )
        .unique()
        .all()
    )
    return [MotorSummaryOut.model_validate(m) for m in motors]


@router.get(
    "/{id}/readings",
    response_model=MotorReadingsResponse,
    summary="Get simulated sensor readings for a motor",
)
def get_motor_readings(
    id: str,
    limit: int = Query(default=50, ge=1, le=1000, description="Max readings to return."),
    offset: int = Query(default=0, ge=0, description="Pagination offset."),
    order: Literal["desc", "asc"] = Query(
        default="desc", description="Sort order by reading timestamp."
    ),
    db: Session = Depends(get_db),
    manager: SimulationManager = Depends(get_simulation_manager),
) -> MotorReadingsResponse:
    """Return persisted simulated sensor readings for a motor by UUID or motor_code."""
    try:
        motor = manager.resolve_motor(db, id)
    except MotorNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    total_count = (
        db.scalar(
            select(func.count(SensorReading.id)).where(SensorReading.motor_id == motor.id)
        )
        or 0
    )

    order_expr = (
        SensorReading.timestamp.desc() if order == "desc" else SensorReading.timestamp.asc()
    )
    readings = list(
        db.scalars(
            select(SensorReading)
            .where(SensorReading.motor_id == motor.id)
            .order_by(order_expr)
            .offset(offset)
            .limit(limit)
        ).all()
    )

    return MotorReadingsResponse(
        motor_id=motor.id,
        motor_code=motor.motor_code,
        motor_name=motor.name,
        status=motor.status,
        total_count=int(total_count),
        returned_count=len(readings),
        readings=[SensorReadingOut.model_validate(r) for r in readings],
    )
