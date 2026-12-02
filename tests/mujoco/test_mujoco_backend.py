"""MuJoCoBackend specifics beyond the shared conformance suite (needs the `mujoco` package)."""
import sys
from pathlib import Path

import pytest

pytest.importorskip("mujoco", reason="mujoco is not installed here: these tests only run in a container with it")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "conformance"))  # simple_profile helper
from simple_profile import make_profile  # noqa: E402

from robot_body.backend import NotLoaded, Refused, Unsupported  # noqa: E402
from robot_body.backend.mujoco import MuJoCoBackend  # noqa: E402

DEMO = Path(__file__).resolve().parents[1] / "fixtures" / "mjcf" / "demo.xml"  # tiny test world


@pytest.fixture
def backend():
    """A loaded physics-only backend on the demo world."""
    sim = MuJoCoBackend()
    sim.load_world(make_profile(), str(DEMO))
    yield sim
    sim.close()


def test_declares_physics_and_camera_only_when_asked():
    assert MuJoCoBackend().capabilities == frozenset({"physics"})
    assert MuJoCoBackend(with_camera=True).capabilities == frozenset({"physics", "camera"})


def test_load_world_without_any_mjcf_is_refused():
    with pytest.raises(Refused, match="mjcf"):
        MuJoCoBackend().load_world(make_profile(), None)


def test_world_can_be_a_mapping_with_the_mjcf_path():
    sim = MuJoCoBackend()
    sim.load_world(make_profile(), {"mjcf": str(DEMO)})
    assert set(sim.joint_state()) == {"lift", "pan", "elbow"}


def test_profile_joint_missing_in_mjcf_is_refused_with_its_name():
    profile = make_profile()
    profile.joints = profile.joints + (profile.joints[0].__class__(**{**vars(profile.joints[1]), "name": "ghost"}),)
    with pytest.raises(Refused, match="ghost"):
        MuJoCoBackend().load_world(profile, str(DEMO))


def test_target_is_reached_by_physics_not_teleported(backend):
    backend.set_joint_targets({"pan": 1.0})
    assert backend.joint_state()["pan"] == 0.0  # nothing moves before a step
    backend.step(0.02)
    mid = backend.joint_state()["pan"]
    assert 0.0 < mid < 1.0  # on the way
    backend.step(3.0)
    assert backend.joint_state()["pan"] == pytest.approx(1.0, abs=0.02)  # arrives


def test_target_beyond_the_profile_limit_is_clipped(backend):
    backend.set_joint_targets({"lift": 5.0})
    backend.step(4.0)
    assert backend.joint_state()["lift"] <= 0.6 + 1e-9


def test_step_reports_whole_physics_steps(backend):
    assert backend.step(0.0123) == pytest.approx(0.012)  # 12 steps of 0.001
    assert backend.sim_time() == pytest.approx(0.012)


def test_same_inputs_give_same_state():
    states = []
    for _ in range(2):
        sim = MuJoCoBackend()
        sim.load_world(make_profile(), str(DEMO))
        sim.set_joint_targets({"pan": 0.7, "elbow": -0.4})
        sim.step(0.5)
        states.append(sim.joint_state())
        sim.close()
    assert states[0] == states[1]


def test_camera_frame_is_rgb8_with_profile_size():
    sim = MuJoCoBackend(with_camera=True)
    sim.load_world(make_profile(with_camera=True), str(DEMO))
    frame = sim.camera_frame("cam0")
    assert frame.encoding == "rgb8" and len(frame) == 4 * 3 * 3 and (frame.width, frame.height) == (4, 3)
    sim.close()


def test_camera_without_capability_is_unsupported(backend):
    with pytest.raises(Unsupported):
        backend.camera_frame("cam0")


def test_camera_missing_in_mjcf_is_refused():
    profile = make_profile(with_camera=True)
    profile.cameras[0].name = "nope"
    sim = MuJoCoBackend(with_camera=True)
    sim.load_world(profile, str(DEMO))
    with pytest.raises(Refused, match="nope"):
        sim.camera_frame("nope")
    sim.close()


def test_camera_name_map_in_world(tmp_path):
    profile = make_profile(with_camera=True)
    profile.cameras[0].name = "front"  # the robot calls it front, the MJCF cam0
    sim = MuJoCoBackend(with_camera=True)
    sim.load_world(profile, {"mjcf": str(DEMO), "cameras": {"front": "cam0"}})
    assert len(sim.camera_frame("front")) == 4 * 3 * 3
    sim.close()


def test_after_close_calls_fail_and_close_twice_is_fine(backend):
    backend.close()
    backend.close()
    with pytest.raises(Exception):
        backend.step(0.1)


def test_unloaded_state_is_not_loaded():
    with pytest.raises(NotLoaded):
        MuJoCoBackend().joint_state()


KCARE_MJCF = Path("/kcare_parent/kcare_sim/sim/mjcf/kcare.xml")  # read-only mount in the sim container
FIXTURE_PROFILE = Path(__file__).resolve().parents[1] / "fixtures" / "profiles" / "kcare.yaml"


@pytest.mark.skipif(not KCARE_MJCF.exists(), reason="the robot MJCF is only mounted in the sim container")
def test_real_robot_mjcf_loads_all_profile_joints_and_holds_home():
    from robot_body.profile import load_profile
    profile = load_profile(FIXTURE_PROFILE)
    sim = MuJoCoBackend(with_camera=True)  # the profile asks for a camera
    sim.load_world(profile, {"mjcf": str(KCARE_MJCF)})
    assert list(sim.joint_state()) == profile.names()  # all joints, profile order
    sim.step(0.2)
    for name, home in ((j.name, j.home.value) for j in profile.joints):
        assert sim.joint_state()[name] == pytest.approx(home, abs=0.05)  # held by the PD targets
    sim.close()
