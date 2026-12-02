"""The service loop: one tick per physics step, state published at the profile rate, wall-clock pacing."""
from pathlib import Path

import pytest

from robot_body.backend.fake import FakeBackend
from robot_body.profile import load_profile
from robot_body.service import RosPort, ServiceCore, run_loop

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "profiles"


class FakeRos(RosPort):
    """Counts publications and serves queued commands."""

    def __init__(self):
        self.published, self.commands = [], []

    def publish_joint_state(self, names, positions, stamp):
        self.published.append(stamp)

    def poll_servo(self):
        return self.commands.pop(0) if self.commands else None


class FakeClock:
    """A wall clock that only moves when the loop sleeps."""

    def __init__(self):
        self.now, self.slept = 0.0, []

    def clock(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


@pytest.fixture
def setup():
    profile = load_profile(FIXTURES / "kcare.yaml")  # state_hz is 30
    backend = FakeBackend(with_camera=True)  # the profile has a camera
    backend.load_world(profile)
    ros = FakeRos()
    return ServiceCore(backend, ros, profile), ros, profile


def test_tick_can_skip_the_publish(setup):
    core, ros, _ = setup
    core.tick(0.01, publish=False)
    assert ros.published == []
    core.tick(0.01)
    assert len(ros.published) == 1  # the default still publishes


def test_state_is_published_at_the_profile_rate_not_every_step(setup):
    core, ros, profile = setup
    wall = FakeClock()
    done = run_loop(core, profile, dt=1 / 120, steps=240, realtime=True, clock=wall.clock, sleep=wall.sleep)
    assert done == 240  # two seconds of physics
    assert len(ros.published) == 60  # 30 Hz for 2 s, from the profile


def test_realtime_sleeps_so_sim_time_follows_the_wall_clock(setup):
    core, _, profile = setup
    wall = FakeClock()
    run_loop(core, profile, dt=0.01, steps=100, clock=wall.clock, sleep=wall.sleep)
    assert wall.now == pytest.approx(1.0)  # 100 steps of 10 ms took one wall second


def test_not_realtime_never_sleeps(setup):
    core, _, profile = setup
    wall = FakeClock()
    run_loop(core, profile, dt=0.01, steps=10, realtime=False, clock=wall.clock, sleep=wall.sleep)
    assert wall.slept == []


def test_should_stop_ends_the_loop_and_on_first_state_fires_once(setup):
    core, ros, profile = setup
    firsts = []
    done = run_loop(core, profile, dt=0.01, realtime=False, should_stop=lambda: len(ros.published) >= 3,
                    on_first_state=lambda: firsts.append(1))
    assert len(ros.published) == 3 and done > 0 and firsts == [1]


def test_a_command_reaches_the_backend_through_the_loop(setup):
    core, ros, profile = setup
    ros.commands.append((["lift_joint"], [0.3]))
    run_loop(core, profile, dt=0.01, steps=3, realtime=False)
    assert core._backend.joint_state()["lift_joint"] == pytest.approx(0.3)
