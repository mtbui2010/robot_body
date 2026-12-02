"""FakeBackend: an ideal, deterministic SimBackend for tests (no physics, no engine)."""
import math

from .base import SimBackend, clip_to_limits, validate_targets, refusal
from .errors import BackendError, NotLoaded


class Frame(bytes):
    """Raw frame bytes that also carry width and height."""

    def __new__(cls, data, width, height):
        frame = super().__new__(cls, data)
        frame.width, frame.height = width, height  # kept so tests can compare with the profile
        return frame


class FakeBackend(SimBackend):
    """Joints jump to the clipped target at the next step; every call is recorded in `calls`."""

    def __init__(self, with_camera=False):
        self.capabilities = frozenset({"physics", "camera"} if with_camera else {"physics"})
        self.calls = []  # ("load_world" | ("targets", d) | "step" | "reset" | "close")
        self._profile = None
        self._state, self._pending, self._time = {}, {}, 0.0
        self._closed = False

    @classmethod
    def minimal(cls):
        """The smallest fake: physics only, no camera."""
        return cls(with_camera=False)

    def _check_ready(self):
        """Raise if closed or not loaded yet."""
        if self._closed:
            raise BackendError("backend is closed")
        if self._profile is None:
            raise NotLoaded("call load_world first")

    def load_world(self, profile, world=None):
        self._check_closed()
        self.calls.append("load_world")
        self._profile = profile
        self._home()

    def _check_closed(self):
        if self._closed:
            raise BackendError("backend is closed")

    def _home(self):
        """Joints at home, no pending targets, time 0."""
        self._state = {j.name: float(j.home.value) for j in self._profile.joints}
        self._pending, self._time = {}, 0.0

    def joint_state(self):
        self._check_ready()
        return dict(self._state)

    def set_joint_targets(self, targets):
        self._check_ready()
        clean = validate_targets(self._state, targets)  # all or nothing
        self.calls.append(("targets", dict(clean)))
        self._pending.update(clip_to_limits(self._profile, clean))

    def step(self, dt):
        self._check_ready()
        if not math.isfinite(dt) or dt < 0:
            raise ValueError(f"dt must be finite and >= 0, got {dt!r}")
        self.calls.append("step")
        self._state.update(self._pending)  # ideal joints reach their target
        self._pending = {}
        self._time += dt
        return dt

    def sim_time(self):
        self._check_ready()
        return self._time

    def reset(self):
        self._check_ready()
        self.calls.append("reset")
        self._home()

    def camera_frame(self, name):
        self.require("camera")  # Unsupported even before load_world
        self._check_ready()
        for camera in self._profile.cameras:
            if camera.name == name:
                return self._grid(*camera.size_wh.value)
        raise refusal(f"unknown camera {name!r}")

    @staticmethod
    def _grid(width, height):
        """A deterministic gray gradient, one byte per pixel."""
        return Frame(bytes((x + y) % 256 for y in range(height) for x in range(width)),
                     width, height)

    def close(self):
        if not self._closed:
            self.calls.append("close")
        self._closed = True
