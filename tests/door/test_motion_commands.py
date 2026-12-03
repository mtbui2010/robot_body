"""GET /joint_states also carries the commanded targets when the provider can tell them; else it is unchanged."""
import pytest

from robot_body.door.motion_routes import get_reply


class Plain:
    def joint_state(self):
        return {"grip": 0.6}


class Commanded(Plain):
    def __init__(self, commands):
        self.commands = commands

    def joint_commands(self):
        return self.commands


def reply(provider):
    return get_reply(provider, "/joint_states", "")


def test_the_commanded_targets_are_reported_next_to_the_positions():
    body, code = reply(Commanded({"grip": 1}))
    assert (code, body) == (200, {"joints": {"grip": 0.6}, "commands": {"grip": 1.0}})
    assert isinstance(body["commands"]["grip"], float)


def test_no_joint_at_rest_is_an_empty_map_not_a_missing_one():
    assert reply(Commanded({}))[0]["commands"] == {}


@pytest.mark.parametrize("provider", [Plain(), Commanded(None)])
def test_a_provider_that_cannot_tell_leaves_the_reply_as_it_was(provider):
    assert reply(provider) == ({"joints": {"grip": 0.6}}, 200)
