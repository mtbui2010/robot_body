"""SymbolicBackend: a SimBackend with ideal joints and a symbolic world beside them (no physics).

The joints are numeric and profile-shaped (each equals its clipped target at once), so the
same service loop and conformance suite apply. The symbolic world is injected, not imported.
"""
import inspect
import math
from typing import Any, Protocol

from .base import SimBackend, clip_to_limits, refusal, validate_targets
from .errors import BackendError, NotLoaded


class SymbolicWorld(Protocol):
    """What the backend needs from a symbolic world (symbolic_robot's robot fits it)."""

    def call(self, skill: str, **args) -> Any:
        """Run a skill; returns an object with ok, msg and duration_s."""

    def snapshot(self) -> dict:
        """The world as JSON-able data."""

    def reset(self) -> None:
        """Back to the start state."""


class SymbolicBackend(SimBackend):
    """Ideal joints plus skills and symbolic state; time moves by step() and skill durations."""

    capabilities = frozenset({"skills", "symbolic_state"})  # never physics or camera

    def __init__(self):
        self._profile = None
        self._world = None
        self._state, self._time = {}, 0.0
        self._closed = False

    def _check_ready(self):
        """Raise if closed or no world is loaded yet."""
        if self._closed:
            raise BackendError("backend is closed")
        if self._world is None:
            raise NotLoaded("call load_world first")

    def load_world(self, profile, world=None):
        """`world` is a SymbolicWorld or a callable that returns one; joints go to home."""
        if self._closed:
            raise BackendError("backend is closed")
        self.require_profile_needs(profile)  # Unsupported when the profile needs more than we offer
        if world is None:
            raise refusal("symbolic backend needs a world")
        if inspect.isclass(world) or inspect.isroutine(world):
            world = world()  # a factory: build the world now
        self._profile, self._world = profile, world
        self._world.reset()  # a second load_world starts fresh
        self._home()

    def _home(self):
        """Joints at home and time 0."""
        self._state = {j.name: float(j.home.value) for j in self._profile.joints}
        self._time = 0.0

    def joint_state(self):
        self._check_ready()
        return dict(self._state)

    def set_joint_targets(self, targets):
        self._check_ready()
        clean = validate_targets(self._state, targets)  # all or nothing
        self._state.update(clip_to_limits(self._profile, clean))  # ideal: reached at once

    def step(self, dt):
        self._check_ready()
        if not math.isfinite(dt) or dt < 0:
            raise ValueError(f"dt must be finite and >= 0, got {dt!r}")
        self._time += dt  # bookkeeping only; nothing waits in real time
        return dt

    def sim_time(self):
        self._check_ready()
        return self._time

    def reset(self):
        self._check_ready()
        self._world.reset()
        self._home()

    def call_skill(self, name, **args):
        """Run a skill in the world; its duration_s advances sim time. Returns the world's result."""
        self._check_ready()
        result = self._world.call(name, **args)
        self._time += float(getattr(result, "duration_s", 0.0) or 0.0)
        return result

    def symbolic_state(self):
        """{"world": snapshot}; JSON-able and unchanged by step() (time is sim_time())."""
        self._check_ready()
        return {"world": self._world.snapshot()}

    def close(self):
        self._closed = True
