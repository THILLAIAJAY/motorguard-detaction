"""Backend application package for the Industrial Motor Overheating Detection prototype."""

from pathlib import Path
import sys

# Ensure repository root (which houses the shared `simulation` package) is importable
# when commands like `uvicorn app.main:app` or `pytest` run from `backend/`.
_REPO_ROOT = Path(__file__).resolve().parents[2]
if (_REPO_ROOT / "simulation").exists() and str(_REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(_REPO_ROOT))
