"""Pure helpers of the Isaac backend: home pose, URDF limit parity, gains from the profile. No engine."""
from pathlib import Path
from types import SimpleNamespace

from robot_body.backend import isaac_gains, isaac_pose
from robot_body.profile import load_profile

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "profiles"
URDF = """<robot name="r">
  <joint name="lift" type="prismatic"><limit lower="0.1" upper="0.6" effort="9"/></joint>
  <joint name="pan" type="revolute"><limit lower="-1.5" upper="1.5" effort="9"/></joint>
  <joint name="fixed1" type="fixed"/>
  <joint name="half" type="revolute"><limit lower="0.0"/></joint>
</robot>"""


def fact(value, source="sourced"):
    """A profile fact stand-in."""
    return SimpleNamespace(value=value, source=source, ref="test ref")


def joint(name, lower, upper, home, **optional):
    """A profile joint stand-in with optional gain, damping or effort_limit facts."""
    return SimpleNamespace(name=name, lower=fact(lower), upper=fact(upper), home=fact(home), **optional)


def profile_of(*joints):
    """A profile stand-in made of the given joints."""
    return SimpleNamespace(name="demo", joints=tuple(joints))


def test_urdf_limits_keep_only_joints_with_both_bounds(tmp_path):
    path = tmp_path / "r.urdf"
    path.write_text(URDF)
    assert isaac_pose.urdf_limits(path) == {"lift": (0.1, 0.6), "pan": (-1.5, 1.5)}


def test_home_pose_is_the_profile_home_clamped_into_the_urdf_limits():
    profile = profile_of(joint("lift", 0.0, 0.6, 0.0), joint("pan", -2.0, 2.0, 0.3))
    pose, notes = isaac_pose.home_pose(profile, {"lift": (0.1, 0.6), "pan": (-1.5, 1.5)})
    assert pose == {"lift": 0.1, "pan": 0.3}  # lift was outside the URDF limits
    assert len(notes) == 1 and "lift" in notes[0]  # the change is said, not silent


def test_home_pose_keeps_a_joint_the_urdf_does_not_limit():
    pose, notes = isaac_pose.home_pose(profile_of(joint("pan", -2.0, 2.0, 0.3)), {})
    assert pose == {"pan": 0.3} and notes == []


def test_limit_mismatches_name_each_differing_or_missing_joint():
    profile = profile_of(joint("lift", 0.1, 0.6, 0.2), joint("pan", -1.0, 1.5, 0.0), joint("gone", 0, 1, 0))
    found = isaac_pose.limit_mismatches(profile, {"lift": (0.1, 0.6), "pan": (-1.5, 1.5)})
    assert [line.split(":")[0] for line in found] == ["pan", "gone"]


def test_limit_mismatches_are_empty_when_the_limits_agree_within_tolerance():
    profile = profile_of(joint("lift", 0.1, 0.6, 0.2))
    assert isaac_pose.limit_mismatches(profile, {"lift": (0.1 + 1e-9, 0.6)}) == []


def test_joint_drift_rows_compare_final_with_home():
    rows = isaac_pose.joint_drift(["a", "b"], [0.5, 1.0], {"a": 0.25})
    assert rows == [{"joint": "a", "home": 0.25, "final": 0.5, "abs_diff": 0.25},
                    {"joint": "b", "home": 0.0, "final": 1.0, "abs_diff": 1.0}]  # missing home = 0


def test_gains_come_from_the_profile_joints_with_their_source():
    profile = profile_of(joint("lift", 0, 1, 0, gain=fact(30000), damping=fact(50.0), effort_limit=fact(900.0)),
                         joint("pan", -1, 1, 0, gain=fact(70, "assumed")))
    table, notes = isaac_gains.gains_from_profile(profile)
    assert table["lift"] == {"stiffness": 30000.0, "damping": 50.0, "effort_limit": 900.0,
                             "source": {"stiffness": "sourced: test ref", "damping": "sourced: test ref",
                                        "effort_limit": "sourced: test ref"}}
    assert table["pan"]["damping"] is None and table["pan"]["source"] == {"stiffness": "assumed: test ref"}
    assert any("pan" in n and "damping" in n for n in notes)  # a missing value is noted, never guessed


def test_a_joint_without_a_gain_gets_no_row_and_a_note():
    table, notes = isaac_gains.gains_from_profile(profile_of(joint("pan", -1, 1, 0)))
    assert table == {} and len(notes) == 1 and "pan" in notes[0]


def test_actuator_groups_split_joints_with_and_without_stiffness():
    table = {"lift": {"stiffness": 30000.0, "damping": 50.0, "effort_limit": None, "source": {}}}
    groups = isaac_gains.actuator_groups(table, ["lift", "pan"])
    assert groups["gains"] == {"joint_names_expr": ["lift"], "stiffness": {"lift": 30000.0},
                               "damping": {"lift": 50.0}, "joint_effort_limit": None}  # empty -> None
    assert groups["no_gains"] == {"joint_names_expr": ["pan"], "stiffness": None, "damping": None}


def test_actuator_groups_without_any_gain_has_only_the_no_gains_group():
    assert list(isaac_gains.actuator_groups({}, ["pan"])) == ["no_gains"]


def test_a_loaded_profile_gives_a_gain_row_for_every_joint_with_a_gain():
    profile = load_profile(FIXTURES / "kcare.yaml")
    table, _ = isaac_gains.gains_from_profile(profile)
    with_gain = [j.name for j in profile.joints if j.gain is not None]
    assert list(table) == with_gain and with_gain  # same joints, profile order
