"""SymbolicBackend: ideal joints plus a symbolic world beside them."""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "conformance"))
from simple_profile import make_profile  # noqa: E402
from tiny_world import TinyWorld  # noqa: E402

from robot_body.backend import SimBackend, Unsupported  # noqa: E402
from robot_body.backend.symbolic import SymbolicBackend  # noqa: E402


@pytest.fixture
def backend():
    """A loaded SymbolicBackend over the tiny world."""
    b = SymbolicBackend()
    b.load_world(make_profile(), TinyWorld())
    yield b
    b.close()


def test_is_a_sim_backend_with_skills_and_state_but_no_physics_or_camera():
    assert issubclass(SymbolicBackend, SimBackend)
    assert SymbolicBackend.capabilities == frozenset({"skills", "symbolic_state"})


def test_world_may_be_a_callable_returning_the_world():
    b = SymbolicBackend()
    b.load_world(make_profile(), TinyWorld)  # the class is the callable
    assert b.symbolic_state()["world"]["robot"]["at"] == "door"


def test_skill_duration_advances_sim_time_only_through_call_skill(backend):
    backend.call_skill("move", target="table")
    assert backend.sim_time() == pytest.approx(2.0)
    assert backend.symbolic_state()["world"]["robot"]["at"] == "table"


def test_step_advances_time_without_touching_the_world(backend):
    before = json.dumps(backend.symbolic_state()["world"], sort_keys=True)
    backend.step(1.5)
    assert backend.sim_time() == 1.5
    assert json.dumps(backend.symbolic_state()["world"], sort_keys=True) == before


def test_reset_resets_the_world_joints_and_time(backend):
    backend.call_skill("pick")
    backend.set_joint_targets({"pan": 1.0})
    backend.reset()
    assert backend.symbolic_state()["world"]["cup"]["at"] == "table"
    assert backend.sim_time() == 0.0
    assert backend.joint_state()["pan"] == 0.0


def test_joints_follow_the_clipped_target_at_once(backend):
    backend.set_joint_targets({"pan": 9.0})
    assert backend.joint_state()["pan"] == 1.5  # clipped to the profile upper limit


def test_camera_is_unsupported(backend):
    with pytest.raises(Unsupported):
        backend.camera_frame("cam0")


def test_state_is_json_and_time_is_read_from_sim_time(backend):
    backend.call_skill("pick")
    json.dumps(backend.symbolic_state())
    assert backend.sim_time() == pytest.approx(1.0)
