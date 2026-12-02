"""Contract every backend (sim or not) must satisfy; see docs/backend.md."""
import math

import pytest

from robot_body.backend import KNOWN_CAPABILITIES, BackendError, NotLoaded, Refused, Unsupported


def settle(backend, targets):
    """Send targets; sims also step so the targets take effect."""
    backend.set_joint_targets(targets)
    if hasattr(backend, "step"):
        backend.step(0.1)


def test_capabilities_are_known(fresh):
    assert isinstance(fresh.capabilities, frozenset)
    assert fresh.capabilities <= KNOWN_CAPABILITIES


def test_state_has_every_joint_at_home(loaded):
    backend, profile = loaded
    state = backend.joint_state()
    assert list(state) == [j.name for j in profile.joints]  # profile order
    for joint in profile.joints:
        assert state[joint.name] == pytest.approx(joint.home.value)
        assert isinstance(state[joint.name], float)


def test_target_reaches_state_and_unnamed_joint_is_unchanged(loaded):
    backend, _ = loaded
    settle(backend, {"pan": 0.7})
    state = backend.joint_state()
    assert state["pan"] == pytest.approx(0.7)
    assert state["elbow"] == pytest.approx(0.5)  # not named: keeps its value


def test_targets_are_clipped_to_limits(loaded):
    backend, _ = loaded
    settle(backend, {"lift": 9.0, "pan": -9.0})
    state = backend.joint_state()
    assert state["lift"] == pytest.approx(0.6)
    assert state["pan"] == pytest.approx(-1.5)


@pytest.mark.parametrize("bad", [{"nope": 0.1}, {"pan": math.nan}, {"pan": math.inf}])
def test_bad_target_is_refused_and_state_unchanged(loaded, bad):
    backend, _ = loaded
    before = backend.joint_state()
    with pytest.raises(Refused):
        backend.set_joint_targets({"elbow": 1.0, **bad})  # valid part must not be applied either
    if hasattr(backend, "step"):
        backend.step(0.1)
    assert backend.joint_state() == before


def test_camera_without_capability_raises_unsupported(loaded):
    backend, _ = loaded
    if "camera" in backend.capabilities:
        pytest.skip("backend has a camera")
    with pytest.raises(Unsupported):
        backend.camera_frame("x")


def test_close_twice_then_use_raises_backend_error(loaded):
    backend, _ = loaded
    backend.close()
    backend.close()  # idempotent
    with pytest.raises(BackendError):
        backend.joint_state()
    with pytest.raises(BackendError):
        backend.set_joint_targets({"pan": 0.0})


def test_unloaded_state_raises_not_loaded(fresh):
    with pytest.raises(NotLoaded):
        fresh.joint_state()


def test_same_sequence_gives_same_states(case):
    runs = []
    for _ in range(2):
        backend = case.make()
        backend.load_world(case.profile(), case.world)
        trace = []
        for target in (0.3, -0.4, 9.0):
            settle(backend, {"pan": target})
            trace.append(list(backend.joint_state().items()))
        backend.close()
        runs.append(trace)
    assert runs[0] == runs[1]


def test_unsupported_is_a_backend_error():
    assert issubclass(Unsupported, BackendError)
