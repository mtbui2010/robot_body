"""Helpers of the hardware tests (profile builders); a named module so two conftest.py files never clash."""
from types import SimpleNamespace as NS


def fact(value, source="sourced"):
    """One profile fact (value + origin), shaped like robot_body.profile.Fact."""
    return NS(value=value, source=source, ref="test", assumed=source == "assumed")


def joint(name, lower=-1.0, upper=1.0, home=0.0, vel=1.0, step=None, source="sourced"):
    """One joint with sourced limits unless told otherwise."""
    return NS(name=name, kind="revolute", unit="rad", lower=fact(lower, source), upper=fact(upper, source),
              home=fact(home), max_velocity=None if vel is None else fact(vel, source),
              max_step=None if step is None else fact(step, source), gain=None)


def make_profile(joints=None, allow_assumed_limits=False):
    """A two-joint profile; names and limits are test data only."""
    joints = joints or [joint("j1"), joint("j2", lower=0.0, upper=0.5, home=0.0)]
    return NS(name="t", joints=tuple(joints), allow_assumed_limits=allow_assumed_limits,
              names=lambda: [j.name for j in joints])
