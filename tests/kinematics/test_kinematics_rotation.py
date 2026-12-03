"""Quaternion helpers (x, y, z, w) and the lazy engine import of robot_body.kinematics."""
import math
import subprocess
import sys
from pathlib import Path

import pytest

from robot_body.kinematics import rotation

ROOT = Path(__file__).resolve().parents[2]  # repo root
HALF = math.sqrt(0.5)
QUARTER_Z = (0.0, 0.0, HALF, HALF)  # 90 degrees about z
IDENTITY = (0.0, 0.0, 0.0, 1.0)


def test_package_imports_without_mujoco_and_numpy():
    code = ("import sys; sys.modules['mujoco'] = None; sys.modules['numpy'] = None\n"
            "import robot_body.kinematics as k; assert k.Chain and k.linear_path and k.IKError")
    subprocess.run([sys.executable, "-B", "-c", code], cwd=ROOT, check=True)


def test_rotate_turns_a_vector_about_the_axis():
    assert rotation.rotate(QUARTER_Z, (1.0, 0.0, 0.0)) == pytest.approx((0.0, 1.0, 0.0))


def test_multiply_composes_rotations():
    half_turn = rotation.multiply(QUARTER_Z, QUARTER_Z)
    assert half_turn == pytest.approx((0.0, 0.0, 1.0, 0.0))


def test_rotation_vector_is_the_short_way_for_either_sign():
    negated = tuple(-v for v in QUARTER_Z)  # the same orientation
    for target in (QUARTER_Z, negated):
        vector = rotation.rotation_vector(IDENTITY, target)
        assert vector == pytest.approx((0.0, 0.0, math.pi / 2))
    assert rotation.rotation_vector(QUARTER_Z, QUARTER_Z) == pytest.approx((0.0, 0.0, 0.0))


def test_slerp_goes_halfway_along_the_short_arc():
    eighth = (0.0, 0.0, math.sin(math.pi / 8), math.cos(math.pi / 8))
    negated = tuple(-v for v in QUARTER_Z)
    assert rotation.slerp(IDENTITY, QUARTER_Z, 0.5) == pytest.approx(eighth)
    assert rotation.slerp(IDENTITY, negated, 0.5) == pytest.approx(eighth)
    assert rotation.slerp(IDENTITY, QUARTER_Z, 1.0) == pytest.approx(QUARTER_Z)


def test_unit_quaternion_normalizes_and_refuses_bad_input():
    assert rotation.unit_quaternion((0, 0, 0, 2)) == pytest.approx(IDENTITY)
    for bad in ((0, 0, 0, 0), (0, 0, 1), (float("nan"), 0, 0, 1), "wxyz", None):
        with pytest.raises(ValueError):
            rotation.unit_quaternion(bad)
