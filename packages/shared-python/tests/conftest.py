import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[3] / "services"))
import _pytest_env  # noqa: E402,F401
