"""Registers IsaacBackend in the shared conformance suite: on a fake runtime always, on real Isaac when present."""
import importlib.util
import sys
from pathlib import Path

import pytest
from case_support import Case

sys.path.insert(0, str(Path(__file__).parent.parent / "isaac"))  # the fake runtime lives there
from fake_runtime import FakeRuntime  # noqa: E402

from robot_body.backend.isaac import IsaacBackend  # noqa: E402

JOINTS = ("tail", "elbow", "pan", "lift")  # the engine has an extra joint and its own order
LIMITS = {"lift": (0.1, 0.6), "pan": (-1.5, 1.5), "elbow": (-2.0, 2.0)}


def make_on_fake_runtime():
    """IsaacBackend over the fake runtime: the adapter logic runs the whole suite without an engine."""
    return IsaacBackend("robot.urdf", "/tmp/isaac_out", runtime=FakeRuntime(JOINTS, LIMITS))


def make_on_real_isaac():
    """IsaacBackend over Isaac Lab; skipped when it is not installed (the suite profile has no URDF anyway)."""
    if importlib.util.find_spec("isaaclab") is None:
        pytest.skip("Isaac Lab is not installed")  # the real run is done in the robot repo's container
    pytest.skip("real Isaac needs the robot's URDF: run it from the robot repo that owns the asset")


CASES = [Case("isaac_fake_runtime", make_on_fake_runtime),
         Case("isaac_real", make_on_real_isaac)]
