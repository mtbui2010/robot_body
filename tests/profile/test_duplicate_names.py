"""Names that differ only by case or surrounding whitespace are duplicates (joints, cameras, poses)."""
import pytest

from profile_helpers import good_profile, joint
from robot_body.profile import check_profile, load_profile


def reasons(data):
    """Run the checker on a dict profile and return its reasons (no raise)."""
    return check_profile(load_profile(data, check=False))


@pytest.mark.parametrize("second", ["A", "a ", " a", "\tA\n"])
def test_joint_names_differing_by_case_or_space_are_duplicates(second):
    data = good_profile()
    data["joints"].append(joint(second))
    assert any("duplicate" in r for r in reasons(data))


def test_camera_names_differing_by_case_are_duplicates():
    data = good_profile()
    data["cameras"].append(dict(data["cameras"][0], name="CAM "))
    assert any("camera" in r and "duplicate" in r for r in reasons(data))


def test_pose_names_differing_by_case_are_duplicates():
    data = good_profile()
    data["poses"]["Folded"] = {"a": 0.1}  # same pose name as "folded" up to case
    assert any("pose" in r and "duplicate" in r for r in reasons(data))


def test_joint_named_twice_inside_one_pose_is_a_duplicate():
    data = good_profile()
    data["poses"]["folded"] = {"a": 0.1, "A ": 0.2}
    assert any("pose" in r and "duplicate" in r for r in reasons(data))


def test_good_profile_still_has_no_duplicates():
    assert not any("duplicate" in r for r in reasons(good_profile()))
