"""Checks that apply only when a backend declares the capability."""
import json

import pytest

from case_support import needs
from robot_body.backend import Refused, Unsupported
from robot_body.backend.fake import FakeBackend


def test_camera_frame_matches_profile_and_repeats(loaded):
    backend, profile = loaded
    needs(backend, "camera")
    first = backend.camera_frame("cam0")
    assert isinstance(first, bytes) and len(first) > 0
    assert (first.width, first.height) == profile.cameras[0].size_wh.value
    assert backend.camera_frame("cam0") == first  # deterministic
    with pytest.raises(Refused):
        backend.camera_frame("no_such_camera")


def test_skills_unknown_skill_returns_not_ok_and_time_advances(loaded):
    backend, _ = loaded
    needs(backend, "skills")
    assert backend.call_skill("no_such_skill").ok is False  # a result, not an exception
    before = backend.sim_time()
    result = backend.call_skill(backend.example_skill)
    assert backend.sim_time() == pytest.approx(before + result.duration_s)


def test_symbolic_state_is_json_and_not_changed_by_step(loaded):
    backend, _ = loaded
    needs(backend, "symbolic_state")
    before = json.dumps(backend.symbolic_state(), sort_keys=True)
    backend.step(0.5)
    assert json.dumps(backend.symbolic_state(), sort_keys=True) == before


def test_minimal_fake_has_no_camera():
    assert "camera" not in FakeBackend.minimal().capabilities
    with pytest.raises(Unsupported):
        FakeBackend.minimal().camera_frame("cam0")  # Unsupported before NotLoaded
