"""Run the REAL safety layer (HardwareBackend) against a FakeTransport and print what happens.

Nothing touches a robot, ROS, a network or a serial port: the transport is the in-memory fake.
Run from the repo root:  python3 website/tools/hardware_demo.py
"""
import sys
from pathlib import Path
from types import SimpleNamespace as NS

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # repo root, so robot_body imports

from robot_body.backend.errors import Refused  # noqa: E402
from robot_body.backend.hardware import HardwareBackend  # noqa: E402
from robot_body.backend.transport import FakeTransport  # noqa: E402


def fact(value):
    """A sourced profile fact (same shape as robot_body.profile.Fact)."""
    return NS(value=value, source="sourced", ref="demo", assumed=False)


def make_profile():
    """One joint 'j1': limits -1..1 rad, 1 rad/s (demo numbers, not a robot)."""
    joint = NS(name="j1", kind="revolute", unit="rad", lower=fact(-1.0), upper=fact(1.0), home=fact(0.0),
               max_velocity=fact(1.0), max_step=None, gain=None)
    return NS(name="demo", joints=(joint,), allow_assumed_limits=False, names=lambda: ["j1"])


def attempt(label, backend, transport, targets):
    """Send a command and print what the body did with it."""
    before = len(transport.sent)
    try:
        backend.set_joint_targets(targets)
        sent = transport.sent[before:]
        print(f"{label:<34} asked {targets} -> sent {sent[-1] if sent else None}")
    except Refused as err:
        print(f"{label:<34} asked {targets} -> REFUSED: {err}; sent {transport.sent[before:]}")


def main():
    transport = FakeTransport(state={"j1": 0.0})  # the robot sits at 0.0
    body = HardwareBackend(make_profile(), transport, watchdog_s=1.0)
    body.connect()
    print("armed after connect:", body.is_armed)
    attempt("1. before arm()", body, transport, {"j1": 0.1})
    body.arm()
    attempt("2. armed, 0 s after arming", body, transport, {"j1": 0.5})
    transport.advance(0.2)  # 0.2 s at 1 rad/s allows a 0.2 rad step
    attempt("3. 0.2 s later, big jump", body, transport, {"j1": 5.0})
    attempt("4. a string value", body, transport, {"j1": "0.1"})
    transport.advance(2.0)  # silence longer than the 1 s watchdog
    attempt("5. after 2 s of silence", body, transport, {"j1": 0.1})
    print("armed after watchdog:", body.is_armed)
    body.arm()
    body.estop()
    print("armed after estop:", body.is_armed, "| estopped:", body.estopped)
    try:
        body.arm()
    except Refused as err:
        print("arm() while latched -> REFUSED:", err)
    body.clear_estop()
    body.arm()
    print("after clear_estop() + arm():", body.is_armed)
    print("all sends in order:", transport.sent)


if __name__ == "__main__":
    main()
