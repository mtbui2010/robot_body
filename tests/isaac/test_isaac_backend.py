"""IsaacBackend logic through a fake runtime: order, clip, whole steps, reset, lazy import. No engine."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))  # fake_runtime.py lives beside this file
from fake_runtime import PHYSICS_DT, FakeRuntime  # noqa: E402

sys.path.insert(0, str(Path(__file__).parents[1] / "conformance"))  # the shared stand-in profile
from simple_profile import make_profile  # noqa: E402

from robot_body.backend import NotLoaded, Refused, SimBackend, Unsupported  # noqa: E402
from robot_body.backend.isaac import IsaacBackend  # noqa: E402

URDF_LIMITS = {"lift": (0.1, 0.6), "pan": (-1.5, 1.5), "elbow": (-2.0, 2.0)}


def make(names=("tail", "elbow", "pan", "lift"), limits=URDF_LIMITS):
    """(backend, runtime): the articulation has an extra joint and another order than the profile."""
    runtime = FakeRuntime(names, limits)
    return IsaacBackend("robot.urdf", "/tmp/out", runtime=runtime), runtime


@pytest.fixture
def loaded():
    backend, runtime = make()
    backend.load_world(make_profile())
    yield backend, runtime
    backend.close()


def test_it_is_a_sim_backend_with_physics_and_no_camera():
    backend, _ = make()
    assert isinstance(backend, SimBackend) and backend.capabilities == frozenset({"physics"})
    with pytest.raises(Unsupported):
        backend.camera_frame("cam0")


def test_importing_the_module_pulls_in_no_engine():
    import robot_body.backend.isaac  # noqa: F401
    assert not {"isaaclab", "isaacsim", "omni"} & set(sys.modules)


def test_load_world_starts_the_app_and_builds_the_world_with_the_profile_home(loaded):
    _, runtime = loaded
    kinds = [name for name, _ in runtime.calls]
    assert kinds[:3] == ["start_app", "read_limits", "build_world"]  # the app must come first
    assert dict(runtime.calls)["build_world"]["home"] == {"lift": 0.2, "pan": 0.0, "elbow": 0.5}


def test_joint_state_is_the_profile_joints_in_profile_order_without_the_extra_joint(loaded):
    backend, _ = loaded
    assert list(backend.joint_state()) == ["lift", "pan", "elbow"]  # "tail" stays inside the adapter


def test_load_world_refuses_a_profile_joint_missing_from_the_articulation():
    backend, _ = make(names=("lift", "pan"))
    with pytest.raises(Refused, match="elbow"):
        backend.load_world(make_profile())


def test_targets_are_clipped_by_the_profile_and_bad_ones_change_nothing(loaded):
    backend, runtime = loaded
    backend.set_joint_targets({"lift": 9.0, "pan": -9.0})
    assert dict(runtime.calls)["set_position_targets"] == {"lift": 0.6, "pan": -1.5}
    sent = len(runtime.calls)
    with pytest.raises(Refused):
        backend.set_joint_targets({"pan": 0.1, "nope": 1.0})
    assert len(runtime.calls) == sent  # all or nothing: nothing reached the engine


def test_step_advances_whole_physics_steps_and_returns_the_real_advance(loaded):
    backend, runtime = loaded
    assert backend.step(10.5 * PHYSICS_DT) == 10 * PHYSICS_DT  # the half step is not advanced
    assert backend.sim_time() == 10 * PHYSICS_DT
    assert [n for n, _ in runtime.calls].count("step_once") == 10


def test_a_small_dt_is_carried_over_until_it_makes_a_whole_step(loaded):
    backend, _ = loaded
    assert backend.step(0.5 * PHYSICS_DT) == 0.0  # less than a step: nothing yet
    assert backend.step(0.5 * PHYSICS_DT) == PHYSICS_DT  # the two halves add up
    assert backend.sim_time() == PHYSICS_DT


def test_reset_goes_home_and_time_zero_and_forgets_the_carried_time(loaded):
    backend, _ = loaded
    backend.set_joint_targets({"pan": 1.0})
    backend.step(3.25 * PHYSICS_DT)
    backend.reset()
    assert backend.sim_time() == 0.0 and backend.joint_state()["pan"] == 0.0
    assert backend.step(0.75 * PHYSICS_DT) == 0.0  # the old quarter step was dropped


def test_use_before_load_world_raises_not_loaded():
    backend, _ = make()
    with pytest.raises(NotLoaded):
        backend.step(0.1)


def test_home_outside_the_urdf_limits_is_clamped_and_reported():
    backend, runtime = make(limits={"lift": (0.3, 0.6), "pan": (-1.5, 1.5), "elbow": (-2.0, 2.0)})
    backend.load_world(make_profile())
    assert dict(runtime.calls)["build_world"]["home"]["lift"] == 0.3  # Isaac refuses a home outside its limits
    assert any("lift" in note for note in backend.notes)


def test_a_urdf_limit_that_differs_from_the_profile_is_noted_not_used_to_clip():
    backend, _ = make(limits={"lift": (0.1, 0.6), "pan": (-1.0, 1.0), "elbow": (-2.0, 2.0)})
    backend.load_world(make_profile())
    assert any(line.startswith("pan") for line in backend.parity_notes)
    backend.set_joint_targets({"pan": 1.4})
    backend.step(PHYSICS_DT)
    assert backend.joint_state()["pan"] == 1.4  # the profile limit (1.5) clips, the URDF one does not


def test_close_twice_is_fine_and_use_after_close_is_an_error(loaded):
    backend, runtime = loaded
    backend.close()
    backend.close()
    assert [n for n, _ in runtime.calls].count("close") == 1  # the engine is closed once
    with pytest.raises(Exception, match="closed"):
        backend.joint_state()
