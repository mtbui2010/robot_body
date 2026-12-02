"""Pure safety rules for the real robot: clip a target, watch for silence. No I/O, no clock of its own."""
import math

from .base import refusal


def _limit_value(fact, joint_name, label, allow_assumed):
    """Return a usable limit number; refuse a missing or (unless allowed) assumed one."""
    if fact is None or fact.value is None:
        raise refusal(f"joint {joint_name!r}: no {label} limit in the profile")  # never guess a limit
    if fact.source == "assumed" and not allow_assumed:
        raise refusal(f"joint {joint_name!r}: {label} limit is assumed, not sourced")
    return float(fact.value)


def max_step_for(joint, dt, allow_assumed):
    """Largest allowed move for one command: min(max_step, max_velocity * dt)."""
    velocity = _limit_value(joint.max_velocity, joint.name, "velocity", allow_assumed)
    step = velocity * max(dt, 0.0)  # no time passed means no motion allowed
    if joint.max_step is not None and joint.max_step.value is not None:
        step = min(step, _limit_value(joint.max_step, joint.name, "step", allow_assumed))
    return step


def clip_target(joint, target, last, dt, allow_assumed):
    """Clip target to the joint position limits, then to `last` +- the step limit."""
    if not math.isfinite(target):
        raise refusal(f"joint {joint.name!r}: non-finite target {target!r}")
    lower = _limit_value(joint.lower, joint.name, "lower", allow_assumed)
    upper = _limit_value(joint.upper, joint.name, "upper", allow_assumed)
    clipped = min(max(target, lower), upper)  # position limits first
    step = max_step_for(joint, dt, allow_assumed)
    return min(max(clipped, last - step), last + step)  # then the per-command step limit


class Watchdog:
    """Expires when nothing was fed for `timeout_s` according to the injected clock `now`."""

    def __init__(self, timeout_s, now):
        self.timeout_s = timeout_s  # seconds of silence allowed
        self._now = now  # injected monotonic clock
        self._fed_at = now()  # starts fed

    def feed(self):
        """Record a sign of life (a command sent or a fresh state read)."""
        self._fed_at = self._now()

    def expired(self):
        """True when the silence is longer than the timeout."""
        return self._now() - self._fed_at > self.timeout_s
