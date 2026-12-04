"""Minimal FastAPI skeleton for the ML inference service."""

from datetime import datetime, timezone
from fastapi import FastAPI
from pydantic import BaseModel


class MLHealthResponse(BaseModel):
    """Health check response for the ML service."""

    status: str
    service: str
    version: str
    libraries_ready: dict[str, bool]
    timestamp: datetime


def _check_ml_libraries() -> dict[str, bool]:
    """Verify core ML libraries are importable without running any inference logic."""
    status: dict[str, bool] = {}
    for pkg in ("pandas", "numpy", "sklearn", "xgboost"):
        try:
            __import__(pkg)
            status[pkg] = True
        except ImportError:
            status[pkg] = False
    return status


app = FastAPI(
    title="MotorGuard ML Service",
    version="0.1.0",
    description="ML inference service skeleton (pandas, NumPy, scikit-learn, XGBoost).",
)


@app.get("/health", response_model=MLHealthResponse, summary="ML service health check")
def health_check() -> MLHealthResponse:
    """Return ML service liveness and library availability."""
    return MLHealthResponse(
        status="ok",
        service="motor-overheat-ml",
        version="0.1.0",
        libraries_ready=_check_ml_libraries(),
        timestamp=datetime.now(timezone.utc),
    )
