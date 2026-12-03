"""linear_path: straight tool line with slerp, refused when unreachable or a joint jumps."""
import math

import pytest

pytest.importorskip("mujoco", reason="mujoco is not installed here")

import mujoco  # noqa: E402
from arm7_world import BENT, JOINTS, MJCF, TOOL_POS, TOOL_QUAT, angle_between  # noqa: E402

from robot_body.kinematics import Chain, IKError, linear_path, rotation  # noqa: E402


@pytest.fixture(scope="module")
def model():
    return mujoco.MjModel.from_xml_path(str(MJCF))


@pytest.fixture
def chain(model):
    return Chain(model, "link7", JOINTS, tool_pos=TOOL_POS, tool_quat=TOOL_QUAT)


def distance_to_segment(point, a, b):
    """Distance from a point to the straight segment a-b."""
    ab = [y - x for x, y in zip(a, b)]
    ap = [y - x for x, y in zip(a, point)]
    along = sum(x * y for x, y in zip(ap, ab)) / sum(x * x for x in ab)
    along = min(max(along, 0.0), 1.0)
    return math.dist(point, [x + along * d for x, d in zip(a, ab)])


def test_waypoints_follow_the_straight_line_to_the_target(chain):
    start_pos, quat = chain.forward(BENT)
    target = (start_pos[0] + 0.08, start_pos[1] + 0.05, start_pos[2] - 0.06)
    path = linear_path(chain, BENT, target, quat)
    assert len(path) == math.ceil(math.dist(start_pos, target) / 0.005)
    previous = start_pos
    for waypoint in path:
        assert set(waypoint) == set(JOINTS)
        pos, got_quat = chain.forward({**BENT, **waypoint})
        assert distance_to_segment(pos, start_pos, target) < 3e-4
        assert math.dist(previous, pos) < 0.0055
        assert angle_between(got_quat, quat) < 2e-3
        previous = pos
    assert math.dist(previous, target) < 2e-4


def test_orientation_turns_in_steps_while_the_tool_stays_put(chain):
    pos, quat = chain.forward(BENT)
    turned = rotation.multiply((0.0, 0.0, math.sin(0.24), math.cos(0.24)), quat)  # 0.48 rad, z
    path = linear_path(chain, BENT, pos, turned)
    assert len(path) == 10  # 0.48 rad in steps of at most 0.05
    middle_pos, middle_quat = chain.forward({**BENT, **path[4]})
    assert math.dist(middle_pos, pos) < 2e-4
    assert angle_between(middle_quat, quat) == pytest.approx(0.24, abs=2e-3)
    assert angle_between(chain.forward({**BENT, **path[-1]})[1], turned) < 2e-3


def test_target_equal_to_the_start_gives_one_waypoint(chain):
    pos, quat = chain.forward(BENT)
    path = linear_path(chain, BENT, pos, quat)
    assert len(path) == 1
    assert path[0] == pytest.approx({n: BENT[n] for n in JOINTS})


def test_unreachable_waypoint_raises(chain):
    _, quat = chain.forward(BENT)
    with pytest.raises(IKError, match="waypoint"):
        linear_path(chain, BENT, (1.5, 0.25, 0.8), quat)


def test_reachable_ends_with_an_unreachable_line_raise(model):
    elbow = Chain(model, "link7", ["j4"])  # one joint: the tool can only move on a circle
    start = {"j4": 0.0}
    pos, quat = elbow.forward({"j4": -1.2})
    assert elbow.solve(start, pos, quat)["j4"] == pytest.approx(-1.2, abs=2e-3)  # the end is fine
    with pytest.raises(IKError, match="waypoint"):
        linear_path(elbow, start, pos, quat)


def test_a_joint_jump_between_waypoints_raises(chain):
    start_pos, quat = chain.forward(BENT)
    target = (start_pos[0] + 0.05, start_pos[1], start_pos[2])
    with pytest.raises(IKError, match="jump"):
        linear_path(chain, BENT, target, quat, max_joint_step=1e-4)


def test_step_sizes_must_be_positive(chain):
    pos, quat = chain.forward(BENT)
    for bad in ({"step_m": 0}, {"step_rad": -0.1}, {"max_joint_step": float("nan")}):
        with pytest.raises(ValueError):
            linear_path(chain, BENT, pos, quat, **bad)
