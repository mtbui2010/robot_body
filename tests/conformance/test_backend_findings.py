"""Review findings of round 1 for backends: unknown camera size, fixed-step engines, profile needs."""
from pathlib import Path

import pytest

from robot_body.backend import Unsupported
from robot_body.backend.fake import FakeBackend
from robot_body.backend.symbolic import SymbolicBackend
from robot_body.profile import load_profile

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "profiles"


# ----- a camera whose size the profile does not know -----
def test_camera_with_unknown_size_is_unsupported_not_a_crash():
    profile = load_profile(FIXTURES / "kcare.yaml")  # its camera size_wh is null / assumed
    backend = FakeBackend(with_camera=True)
    backend.load_world(profile)
    with pytest.raises(Unsupported, match="size"):
        backend.camera_frame("femto_color")


def test_frame_names_its_encoding():
    from tests_support import profile_with_camera
    backend = FakeBackend(with_camera=True)
    backend.load_world(profile_with_camera())
    frame = backend.camera_frame("cam0")
    assert frame.encoding == "gray8" and len(frame) == frame.width * frame.height


# ----- an engine with a fixed physics step -----
def loaded_fixed(fixed_dt):
    from tests_support import profile_with_camera
    backend = FakeBackend(fixed_dt=fixed_dt)
    backend.load_world(profile_with_camera())
    return backend


def test_fixed_step_engine_returns_what_it_really_advanced():
    backend = loaded_fixed(0.03)
    advanced = backend.step(0.25)  # 8 whole steps of 0.03
    assert advanced == pytest.approx(0.24)
    assert backend.sim_time() == pytest.approx(advanced)


def test_fixed_step_engine_may_advance_nothing_for_a_tiny_dt():
    backend = loaded_fixed(0.03)
    assert backend.step(0.001) == 0.0
    assert backend.sim_time() == 0.0


def test_fixed_step_rejects_a_bad_dt_like_every_backend():
    with pytest.raises(ValueError):
        loaded_fixed(0.03).step(-1.0)


def test_fixed_dt_must_be_positive_and_finite():
    for bad in (0.0, -0.1, float("nan"), float("inf")):
        with pytest.raises(ValueError):
            FakeBackend(fixed_dt=bad)


# ----- what a profile needs from a backend -----
def test_profile_capability_the_backend_lacks_is_unsupported():
    profile = load_profile(FIXTURES / "kcare.yaml")  # needs camera
    with pytest.raises(Unsupported, match="camera"):
        FakeBackend.minimal().load_world(profile)


def test_profile_capability_the_backend_has_loads():
    profile = load_profile(FIXTURES / "kcare.yaml")
    backend = FakeBackend(with_camera=True)
    backend.load_world(profile)
    assert len(backend.joint_state()) == 11


def test_symbolic_backend_also_checks_profile_needs():
    profile = load_profile(FIXTURES / "kcare.yaml")
    with pytest.raises(Unsupported, match="camera"):
        SymbolicBackend().load_world(profile, world=lambda: None)
