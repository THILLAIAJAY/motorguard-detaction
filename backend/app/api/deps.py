"""API dependency injection helpers."""

from app.db.session import get_db
from app.services.simulator_service import SimulationManager, simulation_manager


def get_simulation_manager() -> SimulationManager:
    """Return the active Virtual Motor Simulator manager instance."""
    return simulation_manager


__all__ = ["get_db", "get_simulation_manager"]
