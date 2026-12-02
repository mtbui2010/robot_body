"""check_profile: each rule from the brief rejects its bad profile and accepts the good one."""
import pytest

from profile_helpers import fact, good_profile, joint
from robot_body.profile import ProfileError, check_profile, load_profile


def reasons(data):
    """Run the checker on a dict profile and return its reasons (no raise)."""
    return check_profile(load_profile(data, check=False))


def test_good_profile_has_no_reasons():
    assert reasons(good_profile()) == []


def test_duplicate_joint_names_rejected():
    data = good_profile()
    data["joints"].append(joint("a"))
    assert any("duplicate" in r and "a" in r for r in reasons(data))


def test_lower_not_below_upper_rejected():
    data = good_profile()
    data["joints"][0] = joint("a", lower=1.0, upper=1.0)
    assert any(r.startswith("joint a:") and "lower" in r for r in reasons(data))


def test_home_outside_limits_rejected():
    data = good_profile()
    data["joints"][0] = joint("a", lower=-1.0, upper=1.0, home=2.0)
    assert any(r.startswith("joint a:") and "home" in r for r in reasons(data))


def test_fact_without_source_rejected():
    data = good_profile()
    del data["joints"][0]["lower"]["source"]
    assert any("source" in r and "lower" in r for r in reasons(data))


def test_sourced_fact_without_ref_rejected():
    data = good_profile()
    data["joints"][0]["upper"] = {"value": 1.0, "source": "sourced", "ref": ""}
    assert any("ref" in r and "upper" in r for r in reasons(data))


def test_assumed_fact_without_note_rejected():
    data = good_profile()
    data["joints"][0]["home"] = {"value": 0.0, "source": "assumed"}
    assert any("note" in r or "ref" in r for r in reasons(data))


def test_unknown_source_rejected():
    data = good_profile()
    data["joints"][0]["lower"] = fact(-1.0, source="guessed")
    assert any("source" in r for r in reasons(data))


def test_unknown_unit_rejected():
    data = good_profile()
    data["joints"][0]["unit"] = "deg"
    assert any("unit" in r for r in reasons(data))


def test_kind_unit_mismatch_rejected():
    data = good_profile()
    data["joints"][0]["unit"] = "m"  # revolute joint measured in metres
    assert any("kind" in r and "unit" in r for r in reasons(data))


def test_pose_with_unknown_joint_rejected():
    data = good_profile()
    data["poses"]["folded"] = {"nope": 0.1}
    assert any("pose folded" in r and "nope" in r for r in reasons(data))


def test_unknown_value_with_assumed_source_is_allowed():
    data = good_profile()
    data["joints"][0]["max_velocity"] = {"value": None, "source": "assumed", "ref": "not in documents"}
    assert reasons(data) == []


def test_load_profile_raises_with_all_reasons():
    data = good_profile()
    data["joints"][0]["unit"] = "deg"
    data["joints"].append(joint("a"))
    with pytest.raises(ProfileError) as err:
        load_profile(data)
    assert "unit" in str(err.value) and "duplicate" in str(err.value)


def test_capabilities_unknown_type_rejected():
    data = good_profile()
    data["capabilities"] = "camera"  # a bare string, not a list
    with pytest.raises(ProfileError):
        load_profile(data)
