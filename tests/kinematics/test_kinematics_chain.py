"""Chain.forward and Chain.solve on the generic 7-joint arm (needs the `mujoco` package)."""
import math
import threading

import pytest

pytest.importorskip("mujoco", reason="mujoco is not installed here")

import mujoco  # noqa: E402
import numpy as np  # noqa: E402
from arm7_world import (BENT, JOINTS, LIMITS, MJCF, TOOL_POS, TOOL_QUAT,  # noqa: E402
                        angle_between)

from robot_body.kinematics import Chain, IKError  # noqa: E402


@pytest.fixture(scope="module")
def model():
    return mujoco.MjModel.from_xml_path(str(MJCF))


@pytest.fixture
def chain(model):
    return Chain(model, "link7", JOINTS, tool_pos=TOOL_POS, tool_quat=TOOL_QUAT)


def assert_reaches(chain, q_start, solution, pos, quat):
    """The solution puts the tool on the target and stays inside the limits."""
    got_pos, got_quat = chain.forward({**q_start, **solution})
    assert math.dist(got_pos, pos) < 2e-4
    assert angle_between(got_quat, quat) < 2e-3
    for name, value in solution.items():
        low, high = LIMITS[name]
        assert low <= value <= high, name


def test_forward_at_zero_matches_the_geometry(chain):
    pos, quat = chain.forward({})
    assert pos == pytest.approx((0.0, 0.25, 0.46))
    assert angle_between(quat, TOOL_QUAT) < 1e-6


def test_forward_matches_the_engine_with_tool_offset(model, chain):
    data = mujoco.MjData(model)
    for name, value in BENT.items():
        data.qpos[model.joint(name).qposadr[0]] = value
    mujoco.mj_forward(model, data)
    body = data.body("link7")
    expected = body.xpos + body.xmat.reshape(3, 3) @ np.array(TOOL_POS)
    pos, _ = chain.forward(BENT)
    assert pos == pytest.approx(tuple(expected))


def test_forward_uses_joints_outside_the_chain(chain):
    low, _ = chain.forward({**BENT, "lift": -0.3})
    high, _ = chain.forward({**BENT, "lift": 0.0})
    assert high[2] - low[2] == pytest.approx(0.3)
    assert high[:2] == pytest.approx(low[:2])


def test_solve_reaches_poses_taken_from_other_joint_values(chain):
    rng = np.random.default_rng(7)
    for _ in range(25):
        wanted = {n: BENT[n] + rng.uniform(-0.35, 0.35) for n in JOINTS}
        wanted = {n: float(np.clip(v, *LIMITS[n])) for n, v in wanted.items()}
        pos, quat = chain.forward({**BENT, **wanted})
        solution = chain.solve(BENT, pos, quat)
        assert set(solution) == set(JOINTS)
        assert_reaches(chain, BENT, solution, pos, quat)


def test_solve_keeps_the_lift_of_the_start_pose(chain):
    start = {**BENT, "lift": -0.35}
    pos, quat = chain.forward({**start, "j4": -1.0})
    assert_reaches(chain, start, chain.solve(start, pos, quat), pos, quat)


def test_solve_at_the_current_pose_does_not_move(chain):
    pos, quat = chain.forward(BENT)
    solution = chain.solve(BENT, pos, quat)
    assert solution == pytest.approx({n: BENT[n] for n in JOINTS})


def test_solve_clamps_a_start_just_outside_the_limits(chain):
    pos, quat = chain.forward(BENT)
    solution = chain.solve({**BENT, "j6": 1.6005}, pos, quat)
    assert_reaches(chain, BENT, solution, pos, quat)


def test_unreachable_target_raises_ik_error_not_value_error(chain):
    _, quat = chain.forward(BENT)
    with pytest.raises(IKError) as caught:
        chain.solve(BENT, (3.0, 0.0, 1.0), quat)
    assert not isinstance(caught.value, ValueError)  # a caller tells bad input from no solution
    assert caught.value.position_error > 1.0


def test_joint_limits_are_never_passed(model):
    wrist = Chain(model, "link7", ["j7"])  # one joint, range -1.6..1.6
    beyond = (math.sin(1.2), 0.0, 0.0, math.cos(1.2))  # 2.4 rad about x
    pos, _ = wrist.forward({})
    with pytest.raises(IKError):
        wrist.solve({}, pos, beyond)


def test_solve_refuses_bad_targets(chain):
    pos, quat = chain.forward(BENT)
    bad = [((float("nan"), 0, 0), quat), ((0, 0), quat), (pos, (0, 0, 0, 0)), (None, quat)]
    for bad_pos, bad_quat in bad:
        with pytest.raises(ValueError):
            chain.solve(BENT, bad_pos, bad_quat)


def test_unknown_or_non_finite_joint_values_are_refused(chain):
    for bad in ({"nope": 0.1}, {"j1": float("inf")}, {"box_free": 0.0}, {"j1": "a"}):
        with pytest.raises(ValueError):
            chain.forward(bad)


def test_bad_chain_definitions_are_refused(model):
    cases = [("nobody", JOINTS), ("link7", ["nope"]), ("link7", []), ("link7", ["j1", "j1"]),
             ("link3", ["j5"]),  # j5 does not move link3
             ("box", ["box_free"])]  # not a one-value joint
    for body, joints in cases:
        with pytest.raises(ValueError):
            Chain(model, body, joints)


def test_never_writes_to_the_callers_data_or_model(model, chain):
    data = mujoco.MjData(model)
    data.qpos[model.joint("j4").qposadr[0]] = -0.7
    before_qpos, before_qpos0 = data.qpos.copy(), model.qpos0.copy()
    pos, quat = chain.forward(BENT)
    chain.solve(BENT, pos, quat)
    assert np.array_equal(data.qpos, before_qpos)
    assert np.array_equal(model.qpos0, before_qpos0)


def test_concurrent_callers_get_their_own_answer(chain):
    poses = [{**BENT, "j1": -0.1 * k} for k in range(6)]
    expected = [chain.forward(q)[0] for q in poses]
    wrong = []

    def check(index):
        for _ in range(200):
            if chain.forward(poses[index])[0] != pytest.approx(expected[index]):
                wrong.append(index)

    threads = [threading.Thread(target=check, args=(k,)) for k in range(len(poses))]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()
    assert wrong == []
