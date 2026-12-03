"""Shared helpers of the kinematics tests: the generic 7-joint arm of tests/fixtures/mjcf/arm7.xml."""
import math
from pathlib import Path

MJCF = Path(__file__).resolve().parents[1] / "fixtures" / "mjcf" / "arm7.xml"
JOINTS = [f"j{i}" for i in range(1, 8)]  # the chain, shoulder to flange
TOOL_POS, TOOL_QUAT = (0.0, 0.0, -0.1), (1.0, 0.0, 0.0, 0.0)  # below the flange, flipped about x
LIMITS = {"j1": (-3.14, 3.14), "j2": (-0.2, 3.0), "j3": (-3.14, 3.14), "j4": (-2.6, 0.5),
          "j5": (-3.14, 3.14), "j6": (-1.6, 1.6), "j7": (-1.6, 1.6)}  # as written in the MJCF
BENT = {"lift": -0.1, "j1": -0.3, "j2": 0.3, "j3": 0.1, "j4": -1.3, "j5": 0.0, "j6": 0.2,
        "j7": 0.0}  # a bent, non-singular start pose


def angle_between(a, b):
    """Smallest rotation angle between two (x, y, z, w) quaternions."""
    dot = abs(sum(x * y for x, y in zip(a, b)))
    return 2.0 * math.acos(min(1.0, dot))
