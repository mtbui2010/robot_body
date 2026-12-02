"""load_profile: dict and yaml input, accessors, order, and `extends:` resolution."""
import pytest
import yaml

from profile_helpers import fact, good_profile, joint
from robot_body.profile import ProfileError, load_profile


def write(path, data):
    """Write a dict as yaml and return the path."""
    path.write_text(yaml.safe_dump(data, sort_keys=False), encoding="utf-8")
    return path


def test_load_from_dict_keeps_joint_order():
    profile = load_profile(good_profile())
    assert profile.names() == ["a", "b"]  # order is the contract


def test_load_from_yaml_path(tmp_path):
    profile = load_profile(write(tmp_path / "p.yaml", good_profile()))
    assert profile.name == "demo" and len(profile.joints) == 2


def test_limits_and_joint_lookup():
    profile = load_profile(good_profile())
    assert profile.limits() == {"a": (-1.0, 1.0), "b": (0.0, 0.5)}
    assert profile.joint("b").unit == "m"
    with pytest.raises(ProfileError):
        profile.joint("missing")


def test_capabilities_is_frozenset_and_poses_are_plain():
    profile = load_profile(good_profile())
    assert profile.capabilities == frozenset({"camera"})
    assert profile.poses == {"folded": {"a": 0.5}}


def test_optional_joint_facts_are_none_when_absent():
    joint_a = load_profile(good_profile()).joint("a")
    assert joint_a.max_velocity is None and joint_a.gain is None


def test_assumed_flag_on_fact():
    data = good_profile()
    data["joints"][0]["home"] = fact(0.0, source="assumed", ref="no source found")
    assert load_profile(data).joint("a").home.assumed is True


def test_allow_assumed_limits_defaults_false():
    assert load_profile(good_profile()).allow_assumed_limits is False


def test_extends_child_overrides_per_key(tmp_path):
    base = write(tmp_path / "base.yaml", good_profile())
    child = {"name": "child", "extends": "base.yaml", "ports": {"slot": fact(3)}}
    profile = load_profile(write(tmp_path / "child.yaml", child))
    assert profile.name == "child" and profile.extends == "base.yaml"
    assert profile.ports["slot"].value == 3  # overridden
    assert profile.names() == ["a", "b"]  # inherited
    assert base.exists()


def test_extends_merges_joints_by_name(tmp_path):
    write(tmp_path / "base.yaml", good_profile())
    child = {"name": "child", "extends": "base.yaml",
             "joints": [{"name": "a", "upper": fact(0.8)}, joint("c")]}
    profile = load_profile(write(tmp_path / "child.yaml", child))
    assert profile.names() == ["a", "b", "c"]  # parent order, new joints appended
    assert profile.limits()["a"] == (-1.0, 0.8)  # only `upper` replaced


def test_extends_cycle_rejected(tmp_path):
    write(tmp_path / "x.yaml", {"name": "x", "extends": "y.yaml"})
    write(tmp_path / "y.yaml", {"name": "y", "extends": "x.yaml"})
    with pytest.raises(ProfileError) as err:
        load_profile(tmp_path / "x.yaml")
    assert "cycle" in str(err.value)


def test_extends_missing_file_rejected(tmp_path):
    path = write(tmp_path / "x.yaml", {"name": "x", "extends": "nope.yaml"})
    with pytest.raises(ProfileError):
        load_profile(path)


def test_extends_in_dict_resolves_against_base_dir(tmp_path):
    write(tmp_path / "base.yaml", good_profile())
    profile = load_profile({"name": "c", "extends": "base.yaml"}, base_dir=tmp_path)
    assert profile.names() == ["a", "b"]


def test_invalid_yaml_root_rejected(tmp_path):
    path = tmp_path / "bad.yaml"
    path.write_text("- just\n- a list\n", encoding="utf-8")
    with pytest.raises(ProfileError):
        load_profile(path)
