"""The shared sim-service core: order, clip, publish, one tick. No ROS, no engine."""
import math
from pathlib import Path

import pytest

from robot_body.backend.fake import FakeBackend
from robot_body.profile import load_profile
from robot_body.service import RosPort, ServiceCore, ServiceError, contract

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "profiles"


class FakeRos(RosPort):
    """Records what the core publishes; serves queued servo commands."""

    def __init__(self):
        self.published = []  # (names, positions, stamp)
        self.commands = []  # queued (names, positions)
        self.closed = False

    def publish_joint_state(self, names, positions, stamp):
        self.published.append((list(names), list(positions), stamp))

    def poll_servo(self):
        return self.commands.pop(0) if self.commands else None

    def close(self):
        self.closed = True


@pytest.fixture
def kcare():
    return load_profile(FIXTURES / "kcare.yaml")


@pytest.fixture
def core(kcare):
    backend = FakeBackend(with_camera=True)
    backend.load_world(kcare)
    ros = FakeRos()
    return ServiceCore(backend, ros, kcare), ros, backend


def test_ordered_follows_the_wanted_names_and_rejects_a_missing_one():
    assert contract.ordered(["b", "a"], [2, 1], ["a", "b"]) == [1, 2]
    with pytest.raises(KeyError):
        contract.ordered(["a"], [1], ["a", "z"])


def test_servo_targets_clip_with_the_profile_and_skip_unknown_and_nan(kcare):
    lift = kcare.joint("lift_joint")
    names = ["lift_joint", "base_forward", "joint1"]
    targets = contract.servo_targets(kcare, names, [lift.upper.value + 5.0, 1.0, math.nan])
    assert targets == {"lift_joint": lift.upper.value}  # clipped; base_forward and nan are skipped


def test_topics_and_rate_come_from_the_profile(kcare):
    assert contract.joint_states_topic(kcare) == "/joint_states"
    assert contract.command_topic(kcare) == "/sim/arm_servo"
    assert contract.state_hz(kcare) == 30


def test_a_profile_without_a_command_topic_is_refused():
    aiworker = load_profile(FIXTURES / "aiworker.yaml")
    with pytest.raises(ServiceError, match="command_topic"):
        contract.command_topic(aiworker)


def test_tick_applies_the_command_steps_and_publishes_in_profile_order(core, kcare):
    service, ros, backend = core
    lift = kcare.joint("lift_joint")
    ros.commands.append((["lift_joint"], [lift.upper.value + 1.0]))
    advanced = service.tick(0.1)
    names, positions, stamp = ros.published[-1]
    assert advanced == pytest.approx(0.1) and stamp == pytest.approx(backend.sim_time())
    assert names == kcare.names() and len(positions) == 11
    assert positions[0] == lift.upper.value  # the clipped target was reached


def test_tick_without_a_command_still_publishes(core):
    service, ros, _ = core
    service.tick(0.1)
    assert len(ros.published) == 1


def test_close_closes_the_ros_side_and_the_backend(core):
    service, ros, backend = core
    service.close()
    assert ros.closed and backend.calls[-1] == "close"


def test_apply_command_alone_writes_targets_without_stepping_or_publishing(core, kcare):
    service, ros, backend = core
    ros.commands.append((["lift_joint"], [0.3]))
    before = backend.sim_time()
    assert service.apply_command() is True  # a command was waiting
    assert backend.sim_time() == before  # nothing stepped: the host owns the physics thread
    assert ros.published == []  # and nothing was published
    assert service.apply_command() is False  # the queue is empty now


def test_publish_state_alone_sends_the_state_in_profile_order(core, kcare):
    service, ros, backend = core
    service.publish_state()
    names, positions, _ = ros.published[0]
    assert names == kcare.names()  # the contract order
    assert positions == list(backend.joint_state().values())
