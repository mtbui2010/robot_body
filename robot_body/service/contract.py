"""The contract a sim serves, read from the RobotProfile (topics, rate, order). Pure, no ROS."""
import math

from ..backend.base import clip_to_limits


class ServiceError(ValueError):
    """The profile lacks something the service needs (a topic or a rate); nothing is guessed."""


def _contract_value(profile, key):
    """The value of a contract fact; ServiceError when it is absent or unknown (null)."""
    fact = profile.contract.get(key)
    if fact is None or fact.value is None:
        raise ServiceError(f"profile {profile.name!r}: contract has no {key}")
    return fact.value


def joint_states_topic(profile):
    """Topic the state is published on."""
    return str(_contract_value(profile, "joint_states_topic"))


def command_topic(profile):
    """Topic the streamed joint targets arrive on."""
    return str(_contract_value(profile, "command_topic"))


def state_hz(profile):
    """State publish rate in Hz; must be a positive finite number."""
    rate = _contract_value(profile, "state_hz")
    if isinstance(rate, bool) or not isinstance(rate, (int, float)) or not 0 < rate < math.inf:
        raise ServiceError(f"profile {profile.name!r}: state_hz must be a positive number, got {rate!r}")
    return rate


def ordered(names, values, wanted):
    """Values of the `wanted` names, in that order, from parallel lists (KeyError when missing)."""
    by_name = dict(zip(names, values))
    return [by_name[name] for name in wanted]


def servo_targets(profile, names, positions):
    """{joint: target} from a streamed command: known joints, finite values, clipped to the profile."""
    known = set(profile.names())
    wanted = {name: float(value) for name, value in zip(names, positions)
              if name in known and math.isfinite(value)}  # base_forward, unknown names and nan are skipped
    return clip_to_limits(profile, wanted)  # the same clip every backend uses
