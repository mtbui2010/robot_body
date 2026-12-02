"""HardwareBackend: the real robot behind a safety layer.

It talks to the robot only through an injected Transport and never opens a link itself.
"""
import math

from .base import HardwareBackend as HardwareBase
from .base import refusal, validate_targets
from .errors import BackendError, NotLoaded
from .safety import Watchdog, check_joint_limits, check_watchdog_s, clip_target


class HardwareBackend(HardwareBase):
    """Starts disarmed; clips every target; a silent link disarms; estop is latched."""

    capabilities = frozenset()  # no camera unless a later transport offers frames

    def __init__(self, profile, transport, watchdog_s):
        check_watchdog_s(watchdog_s)  # nan or <= 0 would disable the watchdog
        for spec in profile.joints:  # limits are re-checked here, never trusted from the loader
            check_joint_limits(spec)
        self._profile = profile  # joint limits come only from here
        self._joints = {j.name: j for j in profile.joints}  # lookup by name
        self._transport = transport  # injected link (fake in tests)
        self._watchdog_s = watchdog_s  # silence allowed before disarm
        # only a real True loosens the limits: the string "false" must not
        self._allow_assumed = getattr(profile, "allow_assumed_limits", False) is True
        self._watchdog = None  # created at connect (needs the clock)
        self._armed = False  # commands refused until arm()
        self._estopped = False  # latched until clear_estop()
        self._connected = False
        self._closed = False
        self._held = {}  # last finite positions read from the robot
        self._last_target = {}  # step reference: last sent target or last real position
        self._window_start = 0.0  # transport time of arming or the last send

    # ----- lifecycle -----
    def connect(self):
        """Open the transport and take a first state reading."""
        self._check_open()
        self._transport.open()
        self._connected = True
        self._watchdog = Watchdog(self._watchdog_s, self._transport.now)
        self._read_state()  # fills the held positions when the robot already talks

    def close(self):
        """Hold, disarm and close the link; safe to call twice."""
        if self._closed:
            return
        was_armed = self._armed
        self._armed = False
        self._closed = True
        if self._connected:
            if was_armed:  # the robot must not keep the last target after the link goes
                self._send_hold()
            self._transport.close()

    # ----- arming -----
    @property
    def is_armed(self):
        return self._armed

    @property
    def estopped(self):
        return self._estopped

    def arm(self):
        """Allow commands; refused while the estop is latched."""
        self._check_connected()
        if self._estopped:
            raise refusal("arm: estop is latched, call clear_estop() first")
        # the step limit starts from where the robot really is, not from an old target
        self._read_state()
        self._last_target = dict(self._held)
        self._armed = True
        self._watchdog.feed()  # the silence timer starts at arming
        self._window_start = self._transport.now()  # first step window starts now

    def disarm(self):
        """Refuse commands again and hold the robot where it is."""
        was_armed = self._armed
        self._armed = False
        if was_armed and self._connected and not self._closed:
            self._send_hold()

    def estop(self):
        """Disarm at once, latch until clear_estop(), and tell the robot to hold."""
        self._armed = False  # flags first: they hold even if the transport fails below
        self._estopped = True
        if self._connected and not self._closed:
            self._send_hold()

    def clear_estop(self):
        """Explicit first step of re-arming after an estop."""
        self._estopped = False

    # ----- state and commands -----
    def joint_state(self):
        """Last positions for every profile joint, in profile order; checks the watchdog first."""
        self._check_connected()
        self._enforce_watchdog()
        self._read_state()
        missing = [name for name in self._joints if name not in self._held]
        if missing:  # never return a short dict: a missing joint is an error
            raise NotLoaded(f"no valid state read yet for joints {missing}")
        return {name: self._held[name] for name in self._joints}

    def set_joint_targets(self, targets):
        """Validate, clip and send; any refusal sends nothing."""
        self._check_connected()
        self._enforce_watchdog()
        if self._estopped:
            raise refusal("estop is latched")
        if not self._armed:
            raise refusal("disarmed: call arm() first")
        clean = validate_targets(self._joints, targets)
        clipped = self._clip_all(clean)
        self._transport.send(clipped)  # only now does anything leave the process
        self._last_target.update(clipped)  # the next step is measured from this target
        self._window_start = self._transport.now()
        self._watchdog.feed()  # a sent command is a sign of life

    # ----- helpers -----
    def _clip_all(self, clean):
        """Clip every named target; raise on the first refusal so nothing is partly sent."""
        now = self._transport.now()
        dt = now - self._window_start  # time since arming or the last send bounds the move
        out = {}
        for name, value in clean.items():
            last = self._last_target.get(name, self._held.get(name))
            if last is None:  # no reference position: refuse rather than guess
                raise refusal(f"joint {name!r}: position unknown, no state read yet")
            out[name] = clip_target(self._joints[name], value, last, dt, self._allow_assumed)
        return out

    def _read_state(self):
        """Pull one state sample; keep finite positions only; a fresh stamp feeds the watchdog."""
        sample = self._transport.read_state()
        if sample is None:  # a silent robot: nothing to learn, nothing to feed
            return
        positions, stamp = sample
        good = {name: value for name, value in positions.items() if _finite(value)}
        for name in positions.keys() - good.keys():  # a NaN reading is a fault, not a position
            self._held.pop(name, None)
            refusal(f"state of joint {name!r} is not finite ({positions[name]!r}), dropped")
        self._held.update(good)
        fresh = self._transport.now() - stamp <= self._watchdog_s
        if len(good) == len(positions) and fresh:  # only a clean, fresh sample is a sign of life
            self._watchdog.feed()

    def _send_hold(self):
        """Send the last read positions so the robot stops where it is; reset the step reference."""
        self._read_state()  # best effort: the freshest reading is the best hold point
        self._last_target = dict(self._held)
        if self._held:  # nothing known: the real transport must stop the robot by itself
            self._transport.send(dict(self._held))

    def _enforce_watchdog(self):
        """On silence: hold the last read positions, disarm, and refuse the call."""
        if not self._armed or not self._watchdog.expired():
            return  # silence only matters while commands are allowed
        self._armed = False
        self._last_target = dict(self._held)  # the next arm starts from the real position
        if self._held:  # hold where the robot last was
            self._transport.send(dict(self._held))
        raise refusal(f"watchdog: no command or state within {self._watchdog_s} s, disarmed")

    def _check_open(self):
        if self._closed:
            raise BackendError("backend is closed")

    def _check_connected(self):
        self._check_open()
        if not self._connected:  # connect() opens the transport and starts the clock
            raise NotLoaded("call connect() first")


def _finite(value):
    """True for a finite real number."""
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
