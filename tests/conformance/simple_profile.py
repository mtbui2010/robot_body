"""A tiny profile stand-in for conformance tests (same attribute shape as RobotProfile)."""
from types import SimpleNamespace


def fact(value):
    """One value with an origin, like the profile Fact."""
    return SimpleNamespace(value=value, source="assumed", ref="test fixture")


def joint(name, lower, upper, home, kind="revolute", unit="rad"):
    """One joint spec with limits and a home position."""
    return SimpleNamespace(name=name, kind=kind, unit=unit, lower=fact(lower),
                           upper=fact(upper), home=fact(home))


def make_profile(with_camera=False):
    """Three joints (one prismatic, home not at zero) and an optional 4x3 camera."""
    joints = (joint("lift", 0.1, 0.6, 0.2, "prismatic", "m"),
              joint("pan", -1.5, 1.5, 0.0),
              joint("elbow", -2.0, 2.0, 0.5))
    cameras = (SimpleNamespace(name="cam0", size_wh=fact((4, 3))),) if with_camera else ()
    return SimpleNamespace(name="demo", joints=joints, cameras=cameras)
