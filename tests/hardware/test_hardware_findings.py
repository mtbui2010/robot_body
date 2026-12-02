"""Review findings of round 1: step limit from the real position, bad state, bad profile, stop on estop."""
import math

import pytest

from robot_body.backend.errors import BackendError, NotLoaded, Refused
from robot_body.backend.hardware import HardwareBackend
from robot_body.backend.safety import clip_target
from robot_body.backend.transport import FakeTransport
from hw_support import joint, make_profile


def build(joints=None, state=None, watchdog_s=1.0, **profile_args):
    """A connected, disarmed backend over a FakeTransport."""
    transport = FakeTransport(state=state if state is not None else {"j1": 0.0, "j2": 0.0})
    backend = HardwareBackend(make_profile(joints, **profile_args), transport, watchdog_s)
    backend.connect()
    return backend, transport


# ----- step limit measured from the real position -----
def test_step_limit_restarts_from_the_real_position_after_a_watchdog_hold():
    backend, transport = build()
    backend.arm()
    transport.advance(0.9)
    backend.set_joint_targets({"j1": 0.9})  # robot never moved: state stays 0.0
    transport.advance(2.0)  # silence: the watchdog fires and holds
    with pytest.raises(Refused, match="watchdog"):
        backend.set_joint_targets({"j1": 0.5})
    backend.arm()
    transport.advance(0.1)
    backend.set_joint_targets({"j1": -0.5})
    assert transport.sent[-1]["j1"] == pytest.approx(-0.1)  # 1 rad/s * 0.1 s from the real 0.0


def test_step_limit_restarts_from_the_real_position_after_estop():
    backend, transport = build()
    backend.arm()
    transport.advance(0.9)
    backend.set_joint_targets({"j1": 0.9})
    backend.estop()
    backend.clear_estop()
    backend.arm()
    transport.advance(0.1)
    backend.set_joint_targets({"j1": 0.9})
    assert transport.sent[-1]["j1"] == pytest.approx(0.1)


# ----- a non-finite state reading never disables the clip -----
def test_nan_state_does_not_disable_the_step_limit():
    backend, transport = build()
    transport.state["j1"] = math.nan
    with pytest.raises(NotLoaded):
        backend.joint_state()  # j1 has no valid reading
    backend.arm()
    transport.advance(0.1)
    with pytest.raises(Refused, match="unknown"):
        backend.set_joint_targets({"j1": 0.9})
    assert transport.sent == []


def test_clip_target_refuses_a_non_finite_last_position():
    with pytest.raises(Refused, match="last"):
        clip_target(joint("j1"), 0.9, math.nan, 0.1, False)


# ----- the limits themselves are validated -----
@pytest.mark.parametrize("lower,upper", [
    (math.nan, math.nan), (-1.0, math.nan), (-math.inf, math.inf), (1.0, -1.0), (0.5, 0.5)])
def test_bad_position_limits_are_rejected_at_construction(lower, upper):
    profile = make_profile([joint("j1", lower=lower, upper=upper)])
    with pytest.raises(BackendError, match="j1"):
        HardwareBackend(profile, FakeTransport(), 1.0)


@pytest.mark.parametrize("vel", [math.nan, math.inf, 0.0, -1.0])
def test_bad_velocity_limit_is_rejected_at_construction(vel):
    with pytest.raises(BackendError, match="velocity"):
        HardwareBackend(make_profile([joint("j1", vel=vel)]), FakeTransport(), 1.0)


@pytest.mark.parametrize("watchdog_s", [math.nan, math.inf, 0.0, -1.0, None, "1"])
def test_bad_watchdog_is_rejected(watchdog_s):
    with pytest.raises(BackendError, match="watchdog"):
        HardwareBackend(make_profile(), FakeTransport(), watchdog_s)


def test_unknown_source_counts_as_assumed():
    backend, transport = build([joint("j1", source="guess"), joint("j2")])
    backend.arm()
    transport.advance(0.5)
    with pytest.raises(Refused, match="assumed"):
        backend.set_joint_targets({"j1": 0.1})
    assert transport.sent == []


def test_allow_assumed_limits_must_be_a_real_true():
    backend, transport = build([joint("j1", source="assumed"), joint("j2")],
                               allow_assumed_limits="yes")
    backend.arm()
    transport.advance(0.5)
    with pytest.raises(Refused, match="assumed"):
        backend.set_joint_targets({"j1": 0.1})


# ----- the position limit is the last word -----
def test_target_is_inside_the_limits_when_last_is_slightly_outside():
    # last 1.05 is outside [-1, 1] by less than one step (0.1): the result is still inside
    assert clip_target(joint("j1"), 1.0, 1.05, 0.1, False) == 1.0


def test_last_far_outside_the_limits_is_refused():
    with pytest.raises(Refused, match="outside"):
        clip_target(joint("j1"), 1.0, 2.0, 0.1, False)


# ----- stop on disarm, estop and close -----
def test_estop_sends_a_hold_at_the_held_position():
    backend, transport = build(state={"j1": 0.3, "j2": 0.2})
    backend.arm()
    backend.estop()
    assert transport.sent[-1] == {"j1": 0.3, "j2": 0.2}


def test_disarm_sends_a_hold():
    backend, transport = build(state={"j1": 0.3, "j2": 0.2})
    backend.arm()
    backend.disarm()
    assert transport.sent[-1] == {"j1": 0.3, "j2": 0.2}


def test_close_while_armed_sends_a_hold_before_closing():
    backend, transport = build(state={"j1": 0.3, "j2": 0.2})
    backend.arm()
    backend.close()
    assert transport.sent[-1] == {"j1": 0.3, "j2": 0.2}
    assert transport.opened is False


def test_estop_before_any_state_does_not_crash_and_still_latches():
    transport = FakeTransport(state={})
    transport.drop_state()
    backend = HardwareBackend(make_profile(), transport, 1.0)
    backend.connect()
    backend.estop()
    assert backend.estopped and transport.sent == []  # nothing known to hold


# ----- joint_state returns every profile joint, in profile order -----
def test_silent_robot_gives_not_loaded_not_a_short_dict():
    transport = FakeTransport(state={})
    transport.drop_state()
    backend = HardwareBackend(make_profile(), transport, 1.0)
    backend.connect()
    with pytest.raises(NotLoaded, match="j1"):
        backend.joint_state()


def test_joint_state_is_in_profile_order():
    backend, _ = build(state={"j2": 0.2, "j1": 0.1})
    assert list(backend.joint_state()) == ["j1", "j2"]


def test_hardware_backend_declares_capabilities_and_has_no_camera():
    backend, _ = build()
    assert isinstance(backend.capabilities, frozenset)
    with pytest.raises(BackendError):
        backend.camera_frame("cam0")
