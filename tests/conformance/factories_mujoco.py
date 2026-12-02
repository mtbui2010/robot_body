"""Registers MuJoCoBackend in the shared conformance suite (owned by the mujoco stream).

Without the `mujoco` package the list is empty, so no mujoco case is collected (the dedicated
tests in tests/mujoco say so with an explicit skip)."""
import importlib.util
from pathlib import Path

from case_support import Case

DEMO_MJCF = Path(__file__).resolve().parents[1] / "fixtures" / "mjcf" / "demo.xml"  # tiny world


def _make(with_camera):
    """A factory for a MuJoCoBackend with or without the camera capability."""
    from robot_body.backend.mujoco import MuJoCoBackend  # imported late: needs the engine
    return lambda: MuJoCoBackend(with_camera=with_camera)


if importlib.util.find_spec("mujoco") is None:  # no engine here: nothing to register
    CASES = []
else:
    CASES = [Case("mujoco", _make(False), world=str(DEMO_MJCF)),
             Case("mujoco_camera", _make(True), world=str(DEMO_MJCF), with_camera=True)]
