"""damping and effort_limit are joint facts: loaded, listed, checked, and read by the Isaac gain table."""
import pytest

from profile_helpers import fact, good_profile
from robot_body.backend import isaac_gains
from robot_body.profile import ProfileError, load_profile


def profile_with(damping=None, effort=None):
    """A loaded profile whose joint `a` carries the given actuator facts and a gain."""
    data = good_profile()
    data["joints"][0]["gain"] = fact(40.0)  # a gain is needed for the joint to get a table row
    if damping is not None:
        data["joints"][0]["damping"] = fact(damping)
    if effort is not None:
        data["joints"][0]["effort_limit"] = fact(effort)
    return load_profile(data)


def test_absent_actuator_facts_are_none():
    spec = load_profile(good_profile()).joint("a")
    assert spec.damping is None and spec.effort_limit is None  # unknown stays unknown


def test_actuator_facts_are_loaded_and_listed():
    spec = profile_with(damping=2.5, effort=30.0).joint("a")
    assert spec.damping.value == 2.5 and spec.effort_limit.value == 30.0
    assert {"damping", "effort_limit"} <= set(spec.facts())  # facts() feeds the checker and to_dict


def test_actuator_facts_reach_the_json_form():
    joint_dict = profile_with(damping=2.5, effort=30.0).to_dict()["joints"][0]
    assert joint_dict["damping"]["value"] == 2.5  # to_dict keeps them, so check --json shows them


def test_isaac_gain_table_gets_damping_and_effort_from_a_loaded_profile():
    table, _ = isaac_gains.gains_from_profile(profile_with(damping=2.5, effort=30.0))
    assert table["a"]["damping"] == 2.5 and table["a"]["effort_limit"] == 30.0


@pytest.mark.parametrize("field", ["damping", "effort_limit"])
def test_a_non_positive_actuator_fact_is_refused(field):
    data = good_profile()
    data["joints"][0][field] = fact(-1.0)
    with pytest.raises(ProfileError, match=f"{field} must be a positive"):  # loading checks too
        load_profile(data)
