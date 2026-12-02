"""Helper to run make in the toy robot repo (a module of its own: conftest names clash)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOY = ROOT / "tests" / "fixtures" / "toy_robot"


def make(*args, dry=True):
    """Run make in the toy repo with DOCKER=echo (nothing touches a container); -n prints instead of running."""
    cmd = ["make", *(["-n"] if dry else []), *args, "DOCKER=echo", f"PY={sys.executable}"]
    return subprocess.run(cmd, cwd=TOY, capture_output=True, text=True, timeout=60)
