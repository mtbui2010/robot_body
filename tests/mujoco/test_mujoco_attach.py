"""MuJoCoBackend.attach: wrap a model and data that a host program already steps (no engine needed here).

A host such as a sim bridge owns its physics thread, its lock and its own trajectories; the backend
only reads the state and writes the actuator targets, through the same clip every backend uses.
The engine is replaced by a tiny fake so the tests run on any machine."""
import sys
import threading
from pathlib import Path
from types import SimpleNamespace

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "conformance"))  # simple_profile helper
from simple_profile import make_profile  # noqa: E402

from robot_body.backend import mujoco as mujoco_module  # noqa: E402
from robot_body.backend.errors import Unsupported  # noqa: E402
from robot_body.backend.mujoco import MuJoCoBackend  # noqa: E402

JOINTS = ["lift", "pan", "elbow"]  # the joint order of the simple profile


class FakeModel:
    """The few model arrays the backend reads: joint ids, qpos addresses, actuators and their ranges."""

    def __init__(self, ctrl_range, limited=(1, 1, 1)):
        self.nu = 3  # one position actuator per joint
        self.jnt_qposadr = [4, 5, 6]  # qpos index of each joint (not 0..n on purpose)
        self.actuator_trnid = [[0, -1], [1, -1], [2, -1]]  # actuator a drives joint a
        self.actuator_ctrlrange = ctrl_range  # (lo, hi) per actuator
        self.actuator_ctrllimited = limited  # 1 when the range applies

    def joint(self, name):
        """The engine's lookup by name: only .id is used."""
        return SimpleNamespace(id=JOINTS.index(name))


class FakeData:
    """Positions, actuator targets and the clock."""

    def __init__(self):
        self.qpos = [0.0] * 8
        self.ctrl = [0.0] * 3
        self.time = 1.5


@pytest.fixture(autouse=True)
def fake_engine(monkeypatch):
    """Replace the lazy engine import: only the name lookup is needed to map the joints."""
    engine = SimpleNamespace(mjtObj=SimpleNamespace(mjOBJ_JOINT=0),
                             mj_name2id=lambda model, kind, name: JOINTS.index(name) if name in JOINTS else -1)
    monkeypatch.setattr(mujoco_module, "_engine", lambda: engine)


def attached(ctrl_range=((0.1, 0.6), (-1.5, 1.5), (-2.0, 2.0)), limited=(1, 1, 1), **kwargs):
    """A backend attached to fake model and data; returns (backend, data)."""
    data = FakeData()
    backend = MuJoCoBackend()
    backend.attach(make_profile(), FakeModel(list(ctrl_range), limited), data, **kwargs)
    return backend, data


def test_joint_state_reads_the_host_data_in_profile_order():
    backend, data = attached()
    data.qpos[4:7] = [0.3, -0.2, 0.9]  # the host moved the joints
    assert backend.joint_state() == {"lift": 0.3, "pan": -0.2, "elbow": 0.9}


def test_targets_are_written_to_the_actuators_and_clipped_to_the_profile():
    backend, data = attached()
    backend.set_joint_targets({"lift": 0.5, "pan": 9.0})  # pan is far beyond its +-1.5 limit
    assert data.ctrl == [0.5, 1.5, 0.0]


def test_the_engine_ctrl_range_clips_too_when_it_is_tighter_than_the_profile():
    backend, data = attached(ctrl_range=((0.1, 0.6), (-1.0, 1.0), (-2.0, 2.0)))
    backend.set_joint_targets({"pan": 1.4})  # inside the profile (1.5), outside the actuator (1.0)
    assert data.ctrl[1] == 1.0


def test_an_unlimited_actuator_is_not_clipped_by_a_stale_range():
    backend, data = attached(ctrl_range=((0, 0), (0, 0), (0, 0)), limited=(0, 0, 0))
    backend.set_joint_targets({"pan": 1.4})  # the range is not active: only the profile clip applies
    assert data.ctrl[1] == 1.4


def test_step_does_not_advance_time_because_the_host_owns_the_physics_thread():
    backend, data = attached()
    assert backend.step(0.5) == 0.0  # nothing advanced by this call
    assert backend.sim_time() == 1.5  # the clock is the engine's own
    data.time = 2.0
    assert backend.sim_time() == 2.0


def test_the_host_lock_is_held_while_reading_and_writing():
    lock = threading.RLock()
    seen = []

    class Spy:
        """A lock that records every acquisition."""

        def __enter__(self):
            seen.append("in")
            return lock.__enter__()

        def __exit__(self, *exc):
            return lock.__exit__(*exc)

    backend, _ = attached(lock=Spy())
    backend.joint_state()
    backend.set_joint_targets({"lift": 0.2})
    assert seen == ["in", "in"]  # one acquisition per call


def test_on_target_hook_names_the_joints_written_before_the_write():
    calls = []
    backend, data = attached(on_target=lambda names: calls.append((list(names), list(data.ctrl))))
    backend.set_joint_targets({"elbow": 1.0, "lift": 0.2})
    assert calls == [(["elbow", "lift"], [0.0, 0.0, 0.0])]  # called first: ctrl still unchanged


def test_reset_is_refused_because_the_host_owns_the_world():
    backend, _ = attached()
    with pytest.raises(Unsupported, match="attached"):
        backend.reset()


def test_close_leaves_the_host_objects_alone():
    backend, data = attached()
    backend.close()
    backend.close()  # twice is fine
    assert data.time == 1.5  # nothing was touched
