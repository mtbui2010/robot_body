"""Action servers' pure logic (goal -> smooth joint motion -> result) on a FakeBackend, no ROS."""
import dataclasses
import math
from pathlib import Path

import pytest

from robot_body.backend.fake import FakeBackend
from robot_body.profile import load_profile
from robot_body.service import ServiceCore
from robot_body.service.actions import ActionRunner, ActionSpec, ActionsError
from robot_body.service.motion import GoalRefused, MotionManager

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "profiles"
ARM = tuple(f"joint{i}" for i in range(1, 8))  # the seven arm joints, goal order
DT = 1.0 / 120.0  # one physics step


class QuietRos:
    """A RosPort stand-in: records states, serves queued servo commands."""

    def __init__(self):
        self.commands, self.published = [], []

    def publish_joint_state(self, names, positions, stamp):
        self.published.append((list(names), list(positions), stamp))

    def poll_servo(self):
        return self.commands.pop(0) if self.commands else None

    def close(self):
        pass


class StuckBackend(FakeBackend):
    """A backend whose joints never move (a jammed arm): targets are accepted and ignored."""

    def set_joint_targets(self, targets):
        return None  # nothing reaches the joints


@pytest.fixture
def profile():
    return load_profile(FIXTURES / "kcare.yaml")


def build(profile, backend_class=FakeBackend, **manager_args):
    """(core, manager, backend, ros) wired together as the service does."""
    backend = backend_class(with_camera=True)  # the kcare profile asks for a camera
    backend.load_world(profile)
    manager, ros = MotionManager(profile, **manager_args), QuietRos()
    return ServiceCore(backend, ros, profile, motion=manager), manager, backend, ros


def run(core, seconds):
    """Tick the core for about `seconds` of sim time."""
    for _ in range(round(seconds / DT)):
        core.tick(DT)


def test_actions_arm_goal_reaches_the_target_and_succeeds(profile):
    core, manager, backend, _ = build(profile)
    home = backend.joint_state()
    goal_values = [home[j] + 0.3 for j in ARM]  # 0.3 rad on every arm joint
    goal = manager.submit(ARM, goal_values)
    run(core, 2.0)
    assert goal.state == "succeeded" and goal.done.is_set()
    for joint, wanted in zip(ARM, goal_values):
        assert backend.joint_state()[joint] == pytest.approx(wanted, abs=0.02)
    assert goal.final == pytest.approx(dict(zip(ARM, goal_values)), abs=0.02)


def test_actions_duration_follows_the_profile_max_velocity(profile):
    _, manager, backend, _ = build(profile)
    speed = profile.joint("joint1").max_velocity.value  # rad/s from the profile fact
    goal = manager.submit(["joint1"], [backend.joint_state()["joint1"] + 0.9])
    assert goal.duration == pytest.approx(0.9 / speed)
    half = manager.submit(["joint1"], [backend.joint_state()["joint1"] + 0.9], scale=0.5)
    assert half.duration == pytest.approx(0.9 / (0.5 * speed))


def test_actions_motion_is_smooth_not_a_jump(profile):
    core, manager, backend, _ = build(profile)
    start = backend.joint_state()["head_joint1"]
    manager.submit(["head_joint1"], [start + 0.5])
    run(core, 0.25)  # a quarter of the 0.5 s move
    middle = backend.joint_state()["head_joint1"]
    assert start < middle < start + 0.25  # smoothstep: well short of half at a quarter of the time


def test_actions_target_is_clipped_to_the_profile_limit(profile):
    core, manager, backend, _ = build(profile)
    upper = profile.joint("lift_joint").upper.value
    goal = manager.submit(["lift_joint"], [upper + 5.0])
    run(core, 12.0)
    assert goal.state == "succeeded"
    assert backend.joint_state()["lift_joint"] == pytest.approx(upper, abs=0.02)


@pytest.mark.parametrize("values", [[0.0], [0.0, math.nan], [0.0, math.inf], ["x", 0.0]])
def test_actions_bad_goal_values_are_refused(profile, values):
    _, manager, _, _ = build(profile)
    with pytest.raises(GoalRefused):
        manager.submit(["head_joint1", "head_joint2"], values)


def test_actions_unknown_joint_is_refused(profile):
    _, manager, _, _ = build(profile)
    with pytest.raises(GoalRefused, match="nope"):
        manager.submit(["nope"], [0.0])


def test_actions_joint_without_max_velocity_is_refused_not_guessed(profile):
    joints = tuple(dataclasses.replace(j, max_velocity=None) if j.name == "joint2" else j
                   for j in profile.joints)
    bare = dataclasses.replace(profile, joints=joints)
    _, manager, _, _ = build(bare)
    with pytest.raises(GoalRefused, match="max_velocity"):
        manager.submit(["joint2"], [0.5])


def test_actions_cancel_holds_where_the_joint_is(profile):
    core, manager, backend, _ = build(profile)
    start = backend.joint_state()["head_joint1"]
    goal = manager.submit(["head_joint1"], [start + 1.0])
    run(core, 0.3)
    manager.cancel(goal)
    run(core, 1.0)  # the old trajectory would have finished by now
    held = backend.joint_state()["head_joint1"]
    assert goal.state == "canceled" and goal.done.is_set()
    assert start < held < start + 1.0 - 0.1  # stopped on the way


def test_actions_a_new_goal_on_the_same_joint_preempts_the_old_one(profile):
    core, manager, backend, _ = build(profile)
    start = backend.joint_state()["head_joint2"]
    first = manager.submit(["head_joint2"], [start + 0.5])
    second = manager.submit(["head_joint2"], [start - 0.2])
    run(core, 2.0)
    assert first.state == "aborted" and "preempted" in first.message
    assert second.state == "succeeded"
    assert backend.joint_state()["head_joint2"] == pytest.approx(start - 0.2, abs=0.02)


def test_actions_goals_on_different_joints_run_together(profile):
    core, manager, backend, _ = build(profile)
    home = backend.joint_state()
    head = manager.submit(["head_joint1"], [home["head_joint1"] + 0.2])
    lift = manager.submit(["lift_joint"], [home["lift_joint"] + 0.1])
    run(core, 3.0)
    assert head.state == "succeeded" and lift.state == "succeeded"


def test_actions_a_streamed_servo_command_on_the_joint_aborts_the_goal(profile):
    core, manager, backend, ros = build(profile)
    start = backend.joint_state()["head_joint1"]
    goal = manager.submit(["head_joint1"], [start + 1.0])
    run(core, 0.2)
    ros.commands.append((["head_joint1"], [start - 0.4]))  # a policy takes over
    run(core, 0.1)
    assert goal.state == "aborted" and "servo" in goal.message
    assert backend.joint_state()["head_joint1"] == pytest.approx(start - 0.4, abs=0.02)


def test_actions_servo_on_other_joints_leaves_the_goal_alone(profile):
    core, manager, backend, ros = build(profile)
    start = backend.joint_state()["head_joint1"]
    goal = manager.submit(["head_joint1"], [start + 0.3])
    ros.commands.append((["joint1"], [0.0]))
    run(core, 1.5)
    assert goal.state == "succeeded"


def test_actions_a_jammed_joint_ends_in_abort_with_the_reason(profile):
    core, manager, _, _ = build(profile, backend_class=StuckBackend, settle_s=0.5)
    goal = manager.submit(["head_joint1"], [0.4])
    run(core, 3.0)
    assert goal.state == "aborted" and "not reached" in goal.message
    assert goal.final["head_joint1"] == pytest.approx(0.0, abs=0.02)  # the real position is reported


def test_actions_feedback_has_the_current_positions(profile):
    core, manager, backend, _ = build(profile)
    goal = manager.submit(["head_joint1"], [backend.joint_state()["head_joint1"] + 0.5])
    run(core, 0.2)
    assert 0.0 < goal.feedback["head_joint1"] < 0.5


def test_actions_a_goal_already_at_the_target_succeeds_at_once(profile):
    core, manager, backend, _ = build(profile)
    goal = manager.submit(["head_joint1"], [backend.joint_state()["head_joint1"]])
    run(core, 0.1)
    assert goal.state == "succeeded"


def test_actions_runner_maps_spec_values_to_result_fields(profile):
    core, manager, backend, _ = build(profile)
    spec = ActionSpec("arm_move_joint", ARM, default_scale=0.6)
    runner = ActionRunner(manager, [spec])
    home = backend.joint_state()
    goal = runner.start("arm_move_joint", [home[j] + 0.1 for j in ARM], scale=0.0)
    assert goal.duration == pytest.approx(0.1 / (0.6 * profile.joint("joint1").max_velocity.value))
    run(core, 2.0)
    result = runner.result(goal)
    assert result.success and result.status == "succeeded"
    assert result.final == pytest.approx([home[j] + 0.1 for j in ARM], abs=0.02)  # spec order


def test_actions_runner_refuses_an_unknown_action_and_a_spec_with_unknown_joints(profile):
    _, manager, _, _ = build(profile)
    runner = ActionRunner(manager, [ActionSpec("head_move", ("head_joint1", "head_joint2"))])
    with pytest.raises(ActionsError, match="no_such"):
        runner.start("no_such", [0.0])
    with pytest.raises(ActionsError, match="ghost"):
        ActionRunner(manager, [ActionSpec("bad", ("ghost",))])


def test_actions_runner_result_of_a_refused_goal_is_a_failure_with_the_reason(profile):
    _, manager, _, _ = build(profile)
    runner = ActionRunner(manager, [ActionSpec("head_move", ("head_joint1", "head_joint2"))])
    result = runner.refuse("head_move", "wrong number of values")
    assert not result.success and result.status == "aborted" and "wrong number" in result.message
    assert len(result.final) == 2  # even a refusal reports where the joints are


@pytest.mark.parametrize("scale", [1.01, 100.0, 1e6])
def test_actions_speed_scale_above_one_is_refused_so_the_profile_speed_is_a_cap(profile, scale):
    _, manager, _, _ = build(profile)
    with pytest.raises(GoalRefused, match="scale"):
        manager.submit(["joint1"], [0.5], scale=scale)


def test_actions_speed_scale_of_exactly_one_is_the_profile_maximum(profile):
    _, manager, _, _ = build(profile)
    goal = manager.submit(["joint1"], [0.5], scale=1.0)  # the limit itself is allowed
    assert goal.duration >= 0.0
