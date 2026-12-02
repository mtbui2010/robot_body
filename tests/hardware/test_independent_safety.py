"""Regression tests from the independent safety check (self-contained, FakeTransport only)."""
import math
from types import SimpleNamespace as NS

import pytest

from robot_body.backend.errors import Refused
from robot_body.backend.hardware import HardwareBackend
from robot_body.backend.transport import FakeTransport


def fact(value, source="sourced"):
    """One profile fact shaped like robot_body.profile.Fact."""
    return NS(value=value, source=source, ref="x", assumed=source == "assumed")


def joint(name, lo=-1.0, hi=1.0, vel=1.0, src="sourced", has_lower=True):
    """One joint; has_lower=False leaves the lower limit missing."""
    return NS(name=name, kind="revolute", unit="rad", lower=fact(lo, src) if has_lower else None,
              upper=fact(hi, src), home=fact(0.0), max_velocity=fact(vel, src), max_step=None, gain=None)


def build(joints=None, allow=False, watchdog=1.0, state=None):
    """A connected, disarmed backend on a FakeTransport; returns (backend, transport)."""
    transport = FakeTransport(state=state if state is not None else {"a": 0.0, "b": 0.0})
    profile = NS(name="t", joints=tuple(joints or [joint("a"), joint("b")]), allow_assumed_limits=allow)
    backend = HardwareBackend(profile, transport, watchdog_s=watchdog)
    backend.connect()
    return backend, transport


def test_command_before_arm_is_refused_and_nothing_sent():
    backend, transport = build()
    with pytest.raises(Refused):
        backend.set_joint_targets({"a": 0.1})
    assert transport.sent == []


def test_target_beyond_the_position_limit_is_clipped():
    backend, transport = build([joint("a", vel=100.0), joint("b")])
    backend.arm()
    transport.advance(1.0)
    backend.set_joint_targets({"a": 5.0})
    assert transport.sent[-1]["a"] == 1.0


def test_step_is_velocity_times_dt_from_the_real_position():
    backend, transport = build([joint("a", -10, 10), joint("b")])
    backend.arm()
    transport.advance(0.5)
    backend.set_joint_targets({"a": 9.0})
    assert transport.sent[-1]["a"] == pytest.approx(0.5)
    transport.state["a"] = 0.2  # the robot is really at 0.2, the last command was 0.5
    transport.advance(0.5)
    backend.set_joint_targets({"a": 9.0})
    assert transport.sent[-1]["a"] == pytest.approx(0.7)  # real + velocity * dt, never 1.0


def test_step_stays_inside_the_position_limit():
    backend, transport = build([joint("a", -1, 0.5), joint("b")], state={"a": 0.4, "b": 0.0})
    backend.arm()
    transport.advance(0.5)
    backend.set_joint_targets({"a": 9.0})
    assert transport.sent[-1]["a"] == 0.5


def test_first_command_right_after_arm_cannot_move():
    backend, transport = build([joint("a", -10, 10), joint("b")])
    backend.arm()
    backend.set_joint_targets({"a": 9.0})
    assert transport.sent[-1]["a"] == 0.0


def test_no_state_means_refused_not_guessed_from_the_last_command():
    backend, transport = build([joint("a", -10, 10), joint("b")])
    backend.arm()
    transport.advance(0.5)
    backend.set_joint_targets({"a": 9.0})  # a command exists now
    sent = len(transport.sent)
    transport.drop_state()  # the robot goes silent: the position is unknown
    transport.advance(0.1)
    with pytest.raises(Refused, match="no state"):
        backend.set_joint_targets({"a": 9.0})
    assert len(transport.sent) == sent


def test_never_any_state_is_refused_with_no_state():
    transport = FakeTransport(state={})
    transport.drop_state()
    profile = NS(name="t", joints=(joint("a"),), allow_assumed_limits=False)
    backend = HardwareBackend(profile, transport, watchdog_s=1.0)
    backend.connect()
    backend.arm()
    transport.advance(0.1)
    with pytest.raises(Refused, match="no state"):
        backend.set_joint_targets({"a": 0.05})
    assert transport.sent == []


def test_missing_limit_is_refused():
    backend, transport = build([joint("a", has_lower=False), joint("b")])
    backend.arm()
    transport.advance(0.1)
    with pytest.raises(Refused):
        backend.set_joint_targets({"a": 0.1})
    assert transport.sent == []


def test_assumed_limit_refused_unless_allowed():
    backend, transport = build([joint("a", src="assumed"), joint("b", src="assumed")])
    backend.arm()
    transport.advance(0.1)
    with pytest.raises(Refused):
        backend.set_joint_targets({"a": 0.05})
    backend, transport = build([joint("a", src="assumed"), joint("b", src="assumed")], allow=True)
    backend.arm()
    transport.advance(0.1)
    backend.set_joint_targets({"a": 0.05})
    assert transport.sent[-1]["a"] == pytest.approx(0.05)


def test_silence_after_a_command_disarms_and_holds():
    backend, transport = build(watchdog=1.0)
    backend.arm()
    transport.advance(0.5)
    backend.set_joint_targets({"a": 0.1})
    transport.drop_state()  # no fresh state either
    transport.advance(2.0)
    sent = len(transport.sent)
    with pytest.raises(Refused, match="watchdog"):
        backend.set_joint_targets({"a": 0.1})
    assert backend.is_armed is False and len(transport.sent) == sent + 1


def test_estop_latches_until_clear_then_arm():
    backend, _ = build()
    backend.arm()
    backend.estop()
    with pytest.raises(Refused):
        backend.set_joint_targets({"a": 0.1})
    with pytest.raises(Refused):
        backend.arm()
    backend.clear_estop()
    backend.arm()
    assert backend.is_armed


BAD_TARGETS = [
    ("nan", {"a": float("nan")}), ("inf", {"a": math.inf}), ("-inf", {"a": -math.inf}),
    ("none", {"a": None}), ("unknown joint", {"zz": 0.1}), ("extra joint", {"a": 0.1, "zz": 0.1}),
    ("empty", {}), ("str", {"a": "0.1"}), ("bool true", {"a": True}), ("bool false", {"a": False}),
    ("nested", {"a": {"x": 1}}), ("list value", {"a": [0.1]}),
    ("none targets", None), ("list targets", [("a", 0.1)]), ("str targets", "a"), ("number targets", 0.1),
]


@pytest.mark.parametrize("targets", [t for _, t in BAD_TARGETS], ids=[n for n, _ in BAD_TARGETS])
def test_bad_targets_are_refused_with_a_reason_and_nothing_is_sent(targets):
    backend, transport = build()
    backend.arm()
    transport.advance(0.5)
    with pytest.raises(Refused) as caught:
        backend.set_joint_targets(targets)
    assert caught.value.reason  # never a raw TypeError or AttributeError
    assert transport.sent == []


def test_empty_command_reason_says_empty():
    backend, transport = build()
    backend.arm()
    with pytest.raises(Refused, match="empty command"):
        backend.set_joint_targets({})


def test_repeated_empty_commands_do_not_keep_the_robot_alive():
    backend, transport = build(watchdog=1.0)
    backend.arm()
    transport.drop_state()  # only commands could feed the watchdog now
    for _ in range(3):
        transport.advance(0.6)
        with pytest.raises(Refused):
            backend.set_joint_targets({})
    assert backend.is_armed is False  # the watchdog fired despite the {} stream
    assert transport.sent  # and a hold was sent


def test_refused_commands_do_not_feed_the_watchdog():
    backend, transport = build(watchdog=1.0)
    backend.arm()
    transport.advance(0.6)
    with pytest.raises(Refused):
        backend.set_joint_targets({"zz": 0.1})
    transport.advance(0.6)  # 1.2 s since arming: the refused command must not have fed it
    with pytest.raises(Refused, match="watchdog"):
        backend.set_joint_targets({"a": 0.0})


def test_disarm_holds_at_the_real_position():
    backend, transport = build()
    backend.arm()
    transport.advance(0.5)
    backend.set_joint_targets({"a": 0.3})
    sent = len(transport.sent)
    backend.disarm()
    assert backend.is_armed is False and transport.sent[sent:] == [{"a": 0.0, "b": 0.0}]
    with pytest.raises(Refused):
        backend.set_joint_targets({"a": 0.1})
