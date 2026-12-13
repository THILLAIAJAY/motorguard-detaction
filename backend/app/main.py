"""FastAPI application entry point."""

from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.api.v1.health import router as health_router
from app.api.v1.motors import router as motors_router
from app.api.v1.router import api_router
from app.api.v1.simulation import router as simulation_router
from app.core.config import get_settings
from app.db.base import Base
from app.db.session import engine
from app.models import motor, operations, simulation, telemetry, user  # noqa: F401
from app.services.simulator_service import simulation_manager

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_: FastAPI):
    """Create database tables if missing and manage simulator startup/shutdown."""
    settings = get_settings()
    try:
        Base.metadata.create_all(bind=engine)
        logger.info("Database tables verified/created successfully.")
    except Exception as exc:
        logger.error("Failed to create database tables on startup: %s", exc)

    if settings.SIMULATION_AUTO_START:
        try:
            await simulation_manager.start(emit_immediate_tick=True)
        except Exception as exc:
            logger.warning("Simulator auto-start deferred (database unavailable?): %s", exc)
    try:
        yield
    finally:
        await simulation_manager.stop()


def create_app() -> FastAPI:
    """Construct and configure the FastAPI application instance."""
    settings = get_settings()

    application = FastAPI(
        title=settings.APP_NAME,
        version=settings.APP_VERSION,
        description=(
            "Software-only simulation prototype for industrial motor overheating "
            "detection, prediction, and prevention."
        ),
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )

    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.BACKEND_CORS_ORIGINS,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    application.include_router(health_router)
    application.include_router(simulation_router)
    application.include_router(motors_router)
    application.include_router(api_router, prefix="/api/v1")

    return application


app = create_app()
