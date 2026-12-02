"""HardwareBackend: the real robot behind a safety layer. Talks only through an injected Transport."""
from .base import HardwareBackend as HardwareBase
from .base import refusal, validate_targets
from .errors import BackendError, NotLoaded
from .safety import Watchdog, clip_target


class HardwareBackend(HardwareBase):
    """Starts disarmed; clips every target; a silent link disarms; estop is latched."""

    capabilities = frozenset()  # no camera unless a later transport offers frames

    def __init__(self, profile, transport, watchdog_s):
        self._profile = profile  # joint limits come only from here
        self._joints = {j.name: j for j in profile.joints}  # lookup by name
        self._transport = transport  # injected link (fake in tests)
        self._watchdog_s = watchdog_s  # silence allowed before disarm
        self._allow_assumed = bool(getattr(profile, "allow_assumed_limits", False))
        self._watchdog = None  # created at connect (needs the clock)
        self._armed = False  # commands refused until arm()
        self._estopped = False  # latched until clear_estop()
        self._connected = False
        self._closed = False
        self._held = {}  # last positions read from the robot
        self._last_target = {}  # last position commanded per joint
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
        """Disarm and close the link; safe to call twice."""
        if self._closed:
            return
        self._armed = False
        self._closed = True
        if self._connected:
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
        self._armed = True
        self._watchdog.feed()  # the silence timer starts at arming
        self._window_start = self._transport.now()  # first step window starts now

    def disarm(self):
        """Refuse commands again."""
        self._armed = False

    def estop(self):
        """Disarm at once and latch until clear_estop()."""
        self._armed = False
        self._estopped = True

    def clear_estop(self):
        """Explicit first step of re-arming after an estop."""
        self._estopped = False

    # ----- state and commands -----
    def joint_state(self):
        """Last positions for every profile joint; checks the watchdog first."""
        self._check_connected()
        self._enforce_watchdog()
        self._read_state()
        return {name: self._held[name] for name in self._joints if name in self._held}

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
        self._last_target.update(clipped)
        self._window_start = self._transport.now()
        self._watchdog.feed()

    # ----- helpers -----
    def _clip_all(self, clean):
        """Clip every named target; raise on the first refusal so nothing is partly sent."""
        now = self._transport.now()
        dt = now - self._window_start  # time since arming or the last send bounds the move
        out = {}
        for name, value in clean.items():
            last = self._last_target.get(name, self._held.get(name))
            if last is None:
                raise refusal(f"joint {name!r}: position unknown, no state read yet")
            out[name] = clip_target(self._joints[name], value, last, dt, self._allow_assumed)
        return out

    def _read_state(self):
        """Pull one state sample; a fresh stamp feeds the watchdog."""
        sample = self._transport.read_state()
        if sample is None:
            return
        positions, stamp = sample
        self._held.update(positions)
        if self._transport.now() - stamp <= self._watchdog_s:
            self._watchdog.feed()

    def _enforce_watchdog(self):
        """On silence: hold the last read positions, disarm, and refuse the call."""
        if not self._armed or not self._watchdog.expired():
            return  # silence only matters while commands are allowed
        self._armed = False
        if self._held:
            self._transport.send(dict(self._held))  # hold where the robot last was
        raise refusal(f"watchdog: no command or state within {self._watchdog_s} s, disarmed")

    def _check_open(self):
        if self._closed:
            raise BackendError("backend is closed")

    def _check_connected(self):
        self._check_open()
        if not self._connected:
            raise NotLoaded("call connect() first")
