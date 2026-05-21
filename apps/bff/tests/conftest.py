import sys
from pathlib import Path

_PATH = Path(__file__).resolve()
sys.path.insert(0, str(_PATH.parents[1]))
sys.path.insert(0, str(_PATH.parents[3] / "services"))
import _pytest_env  # noqa: E402,F401
