"""Safety layer of HardwareBackend, tested only against FakeTransport."""
import pytest

from robot_body.backend.errors import BackendError, Refused
from robot_body.backend.hardware import HardwareBackend
from robot_body.backend.safety import Watchdog, clip_target
from robot_body.backend.transport import FakeTransport
from hw_support import joint, make_profile


def test_starts_disarmed_and_refuses_commands(hw, transport):
    assert hw.is_armed is False
    with pytest.raises(Refused, match="disarmed"):
        hw.set_joint_targets({"j1": 0.1})
    assert transport.sent == []


def test_armed_command_is_sent(hw, transport):
    hw.arm()
    transport.advance(0.5)  # time since arming allows 0.5 rad at 1 rad/s
    hw.set_joint_targets({"j1": 0.1})
    assert transport.sent[-1]["j1"] == pytest.approx(0.1)


def test_lower_limit_clips_a_negative_target(hw, transport):
    hw.arm()
    hw.set_joint_targets({"j2": -3.0})
    assert transport.sent[-1]["j2"] == 0.0  # j2 lower limit is 0.0


def test_position_limit_binds_over_a_long_run(hw, transport):
    hw.arm()
    for _ in range(40):  # walk toward 5.0 in small steps; never exceed the limit
        transport.advance(0.5)
        hw.joint_state()
        hw.set_joint_targets({"j1": 5.0})
        transport.state["j1"] = transport.sent[-1]["j1"]  # the fake robot reaches what was sent
    assert transport.sent[-1]["j1"] == pytest.approx(1.0)


def test_velocity_limit_bounds_the_step(hw, transport):
    hw.arm()
    hw.set_joint_targets({"j1": 0.0})
    transport.advance(0.1)  # 0.1 s at 1 rad/s -> at most 0.1 rad
    hw.set_joint_targets({"j1": 1.0})
    assert transport.sent[-1]["j1"] == pytest.approx(0.1)


def test_watchdog_expiry_disarms_and_holds(hw, transport):
    hw.arm()
    transport.advance(2.0)  # past watchdog_s with no state or command
    with pytest.raises(Refused, match="watchdog"):
        hw.set_joint_targets({"j1": 0.1})
    assert hw.is_armed is False
    assert transport.sent[-1] == {"j1": 0.0, "j2": 0.0}  # held positions


def test_estop_disarms_and_latches(hw, transport):
    hw.arm()
    hw.estop()
    assert hw.is_armed is False and hw.estopped is True
    with pytest.raises(Refused):
        hw.arm()  # latched: arm alone is not enough
    hw.clear_estop()
    hw.arm()
    assert hw.is_armed is True


def test_missing_limit_is_refused_not_guessed(transport):
    prof = make_profile([joint("j1", lower=None, upper=1.0), joint("j2")])
    b = HardwareBackend(prof, transport, watchdog_s=1.0)
    b.connect()
    b.arm()
    with pytest.raises(Refused, match="limit"):
        b.set_joint_targets({"j1": 0.1})
    assert transport.sent == []


def test_missing_velocity_limit_is_refused(transport):
    prof = make_profile([joint("j1", vel=None), joint("j2")])
    b = HardwareBackend(prof, transport, watchdog_s=1.0)
    b.connect()
    b.arm()
    with pytest.raises(Refused, match="velocity"):
        b.set_joint_targets({"j1": 0.1})


def test_assumed_limit_refused_unless_allowed():
    prof = make_profile([joint("j1", source="assumed"), joint("j2")])
    t = FakeTransport(state={"j1": 0.0, "j2": 0.0})
    b = HardwareBackend(prof, t, watchdog_s=1.0)
    b.connect()
    b.arm()
    with pytest.raises(Refused, match="assumed"):
        b.set_joint_targets({"j1": 0.1})
    ok = make_profile([joint("j1", source="assumed"), joint("j2")], allow_assumed_limits=True)
    t2 = FakeTransport(state={"j1": 0.0, "j2": 0.0})
    b2 = HardwareBackend(ok, t2, watchdog_s=1.0)
    b2.connect()
    b2.arm()
    b2.set_joint_targets({"j1": 0.05})
    assert t2.sent


def test_unknown_joint_and_nan_refused(hw, transport):
    hw.arm()
    with pytest.raises(Refused):
        hw.set_joint_targets({"nope": 0.1})
    with pytest.raises(Refused):
        hw.set_joint_targets({"j1": float("nan")})
    assert transport.sent == []


def test_joint_state_has_every_profile_joint(hw):
    assert set(hw.joint_state()) == {"j1", "j2"}


def test_close_is_idempotent_and_use_after_close_fails(hw):
    hw.close()
    hw.close()
    with pytest.raises(BackendError):
        hw.joint_state()


def test_clip_target_and_watchdog_are_pure():
    j = joint("j1")
    assert clip_target(j, 9.0, 0.0, 100.0, False) == 1.0
    now = [0.0]
    w = Watchdog(1.0, lambda: now[0])
    assert not w.expired()
    now[0] = 2.0
    assert w.expired()
    w.feed()
    assert not w.expired()
