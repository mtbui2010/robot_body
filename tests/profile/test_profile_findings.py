"""Review findings of round 1 for the profile: strict flag, duplicates, empty joints, capability names."""
import pytest

from profile_helpers import good_profile, joint
from robot_body.backend import Backend
from robot_body.capabilities import KNOWN_CAPABILITIES
from robot_body.profile import ProfileError, check_profile, load_profile


@pytest.mark.parametrize("value", ["false", "no", "yes", "", 1, 0, [], "true"])
def test_allow_assumed_limits_must_be_a_real_bool(value):
    data = good_profile()
    data["allow_assumed_limits"] = value
    with pytest.raises(ProfileError, match="allow_assumed_limits"):
        load_profile(data, check=False)


def test_allow_assumed_limits_true_and_false_load():
    data = good_profile()
    data["allow_assumed_limits"] = True
    assert load_profile(data).allow_assumed_limits is True
    data["allow_assumed_limits"] = False
    assert load_profile(data).allow_assumed_limits is False


def test_duplicate_joint_in_a_child_list_is_rejected_before_merging(tmp_path):
    import yaml
    parent = good_profile()
    child = {"name": "child", "extends": "parent.yaml",
             "joints": [joint("c"), joint("c", lower=-0.5)]}
    (tmp_path / "parent.yaml").write_text(yaml.safe_dump(parent), encoding="utf-8")
    (tmp_path / "child.yaml").write_text(yaml.safe_dump(child), encoding="utf-8")
    with pytest.raises(ProfileError, match="duplicate.*'c'"):
        load_profile(tmp_path / "child.yaml", check=False)


def test_a_profile_without_joints_is_rejected():
    data = good_profile()
    data["joints"] = []
    data["poses"] = {}
    reasons = check_profile(load_profile(data, check=False))
    assert any("no joints" in r for r in reasons)


def test_unknown_capability_name_is_rejected():
    data = good_profile()
    data["capabilities"] = ["camera", "teleport"]
    reasons = check_profile(load_profile(data, check=False))
    assert any("teleport" in r for r in reasons)


def test_known_capabilities_have_one_source():
    from robot_body.backend import base
    assert base.KNOWN_CAPABILITIES is KNOWN_CAPABILITIES
    assert "camera" in KNOWN_CAPABILITIES and isinstance(KNOWN_CAPABILITIES, frozenset)
    assert Backend.capabilities == frozenset()
