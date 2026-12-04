"""API v1 router aggregator."""

from fastapi import APIRouter

from app.api.v1.health import router as health_router
from app.api.v1.motors import router as motors_router
from app.api.v1.simulation import router as simulation_router

api_router = APIRouter()
api_router.include_router(health_router)
api_router.include_router(simulation_router)
api_router.include_router(motors_router)
