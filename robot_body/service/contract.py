"""The contract a sim serves, read from the RobotProfile (topics, rate, order). Pure, no ROS."""
import math

from ..backend.base import clip_to_limits


class ServiceError(ValueError):
    """The profile lacks something the service needs (a topic or a rate); nothing is guessed."""


def _contract_value(profile, key):
    """The value of a contract fact; ServiceError when it is absent or unknown (null)."""
    fact = profile.contract.get(key)
    # an absent or null fact is an error: a topic or rate is never defaulted
    if fact is None or fact.value is None:
        raise ServiceError(f"profile {profile.name!r}: contract has no {key}")
    return fact.value


def joint_states_topic(profile):
    """Topic the state is published on."""
    return str(_contract_value(profile, "joint_states_topic"))  # e.g. /joint_states


def command_topic(profile):
    """Topic the streamed joint targets arrive on."""
    return str(_contract_value(profile, "command_topic"))  # the streamed servo targets


def state_hz(profile):
    """State publish rate in Hz; must be a positive finite number."""
    rate = _contract_value(profile, "state_hz")  # how often the state is published
    # a bool, a string, 0, a negative number, nan and inf are all refused
    if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not 0 < rate < math.inf:
        raise ServiceError(f"profile {profile.name!r}: state_hz must be > 0, got {rate!r}")
    return rate


def ordered(names, values, wanted):
    """Values of the `wanted` names, in that order, from parallel lists (KeyError when missing)."""
    by_name = dict(zip(names, values))  # the sender may use any order
    return [by_name[name] for name in wanted]  # the contract order is the profile order


def servo_targets(profile, names, positions):
    """{joint: target} from a streamed command: known joints, finite values, clipped."""
    known = set(profile.names())  # only joints the robot has can be targets
    # base_forward, unknown names and nan are skipped
    wanted = {name: float(value) for name, value in zip(names, positions)
              if name in known and math.isfinite(value)}
    return clip_to_limits(profile, wanted)  # the same clip every backend uses
