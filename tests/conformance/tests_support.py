"""Shared stand-in profile for the extra conformance tests (same shape as RobotProfile)."""
from simple_profile import make_profile


def profile_with_camera():
    """Three joints and a 4x3 camera called cam0."""
    return make_profile(with_camera=True)
