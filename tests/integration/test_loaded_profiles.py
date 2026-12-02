"""A backend on a REAL RobotProfile built by load_profile (not a stand-in): schema changes show up here."""
from pathlib import Path

import pytest
import yaml

from robot_body.backend import Refused
from robot_body.backend.fake import FakeBackend
from robot_body.backend.hardware import HardwareBackend
from robot_body.backend.transport import FakeTransport
from robot_body.profile import load_profile

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "profiles"
ROBOTS = [("kcare.yaml", 11), ("aiworker.yaml", 19)]


@pytest.mark.parametrize("file,count", ROBOTS)
def test_fake_backend_runs_a_loaded_profile(file, count):
    profile = load_profile(FIXTURES / file)
    backend = FakeBackend(with_camera=True)
    backend.load_world(profile)
    state = backend.joint_state()
    assert list(state) == profile.names() and len(state) == count  # profile order, every joint
    first = profile.joints[0]
    backend.set_joint_targets({first.name: first.upper.value + 100.0})  # far above the limit
    backend.step(0.1)
    assert backend.joint_state()[first.name] == first.upper.value  # clipped by the profile limit


@pytest.mark.parametrize("file", [name for name, _ in ROBOTS])
def test_hardware_refuses_the_fixture_limits_it_cannot_trust(file):
    profile = load_profile(FIXTURES / file)
    state = {j.name: j.home.value for j in profile.joints}
    transport = FakeTransport(state=state)
    backend = HardwareBackend(profile, transport, watchdog_s=1.0)
    backend.connect()
    backend.arm()
    transport.advance(0.5)
    with pytest.raises(Refused, match="velocity"):  # assumed or missing: refused, never guessed
        backend.set_joint_targets({profile.joints[0].name: profile.joints[0].home.value})
    assert transport.sent == []


def sourced_velocity_profile():
    """The aiworker fixture with a sourced velocity limit on every joint (test data only)."""
    data = yaml.safe_load((FIXTURES / "aiworker.yaml").read_text(encoding="utf-8"))
    for joint in data["joints"]:
        joint["max_velocity"] = {"value": 1.0, "source": "sourced", "ref": "test data"}
    return load_profile(data, base_dir=FIXTURES)


def test_hardware_runs_a_loaded_profile_once_the_limits_are_sourced():
    profile = sourced_velocity_profile()
    state = {j.name: j.home.value for j in profile.joints}
    transport = FakeTransport(state=state)
    backend = HardwareBackend(profile, transport, watchdog_s=1.0)
    backend.connect()
    backend.arm()
    transport.advance(0.1)
    joint = profile.joints[0]
    backend.set_joint_targets({joint.name: joint.home.value + 5.0})
    assert transport.sent[-1][joint.name] <= joint.home.value + 0.1 + 1e-9  # 1 rad/s * 0.1 s
    assert list(backend.joint_state()) == profile.names()
