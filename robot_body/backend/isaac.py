"""IsaacBackend: Isaac Lab as a SimBackend. The robot comes from the profile; the URDF is the world.

PD gains and the home pose come from the profile joints (isaac_gains, isaac_pose); targets are
clipped by the profile limits (the URDF limits are only compared, never used). The engine calls
live in a runtime object (isaac_runtime.IsaacLabRuntime by default, a fake in tests), so this file
has no engine import and its logic is tested without Isaac. See docs/isaac.md.
"""
import logging
import math

from . import isaac_gains, isaac_pose
from .base import SimBackend, clip_to_limits, refusal, validate_targets
from .errors import BackendError, NotLoaded
from .fake import Frame  # raw frame bytes that carry width, height and encoding
from .isaac_camera import CameraMount  # noqa: F401  (re-exported: robot repos import it here)

LOG = logging.getLogger("robot_body.backend.isaac")  # differences and refusals are logged here
EPS = 1e-9  # float slack when counting whole physics steps


class IsaacBackend(SimBackend):
    """Physics from Isaac Lab; time moves in whole physics steps (the real advance is returned)."""

    capabilities = frozenset({"physics"})  # plus "camera" per instance when mounts are given

    def __init__(self, urdf, out_dir, headless=True, runtime=None, cameras=None):
        # the world (a URDF path), where the converted USD goes, and whether a window opens
        self._urdf, self._out_dir, self._headless = urdf, out_dir, headless
        self._cameras = dict(cameras or {})  # {camera name: CameraMount}; none = no camera
        if self._cameras:  # the capability exists only when something is mounted
            self.capabilities = frozenset({"physics", "camera"})
        self._runtime = runtime  # None until load_world: the engine is only touched then
        # nothing is loaded, started or closed yet
        self._profile = None
        self._built = False  # the Isaac world can be built once; later loads reset it
        self._app_started = False
        self._closed = False
        # sim seconds so far; dt asked for but not yet a whole step
        self._time, self._owed = 0.0, 0.0
        # what was changed or differs, for the caller and the logs
        self.notes, self.parity_notes = [], []

    def start_app(self):
        """Start the Isaac app (it must come before any other Isaac use); load_world calls it when
        needed."""
        self._check_open()
        if self._runtime is None:  # the real runtime is imported only now
            from .isaac_runtime import IsaacLabRuntime
            self._runtime = IsaacLabRuntime()
        if not self._app_started:  # one app per process
            if self._cameras:  # the renderer must be switched on before the app starts
                self._runtime.start_app(self._headless, enable_cameras=True)
            else:  # the plain call, as before cameras existed
                self._runtime.start_app(self._headless)
            self._app_started = True
        return self._runtime  # the caller that owns the app loop may use it

    def _check_open(self):
        """Raise when the backend was closed."""
        if self._closed:  # use after close is a caller bug
            raise BackendError("backend is closed")

    def _check_ready(self):
        """Raise when closed or no world is loaded."""
        self._check_open()
        if self._profile is None:  # the world comes first
            raise NotLoaded("call load_world first")

    def load_world(self, profile, world=None):
        """Build the world for the profile (`world` may name another URDF); a second call resets."""
        self._check_open()
        # Unsupported when the profile asks for more than physics
        self.require_profile_needs(profile)
        if self._built:  # Isaac cannot rebuild a stage: back to home instead
            self._profile = profile
            self.reset()
            return
        runtime = self.start_app()  # the app must run before the world is built
        urdf = world if world is not None else self._urdf  # the URDF is the world
        pose, groups = self._plan(profile, runtime.read_limits(urdf))
        if self._cameras:  # the cameras are spawned with the robot
            runtime.build_world(urdf, self._out_dir, pose, groups, cameras=self._cameras)
        else:
            runtime.build_world(urdf, self._out_dir, pose, groups)
        self._built = True  # the stage exists now, even if a joint check below refuses
        self._require_joints(profile, runtime)
        # loaded: joints at home, time 0
        self._profile = profile
        self._time, self._owed = 0.0, 0.0

    def _plan(self, profile, urdf_limits):
        """(home pose, actuator groups) from the profile; notes and parity lines are kept and
        logged."""
        # Isaac refuses a home outside its limits
        pose, notes = isaac_pose.home_pose(profile, urdf_limits)
        # PD gains from the profile joints
        table, gain_notes = isaac_gains.gains_from_profile(profile)
        self.notes = notes + gain_notes
        # a check only, never a clip
        self.parity_notes = isaac_pose.limit_mismatches(profile, urdf_limits)
        for line in self.notes + self.parity_notes:  # every difference leaves a trace
            LOG.warning("isaac: %s", line)
        names = [joint.name for joint in profile.joints]  # profile order
        return pose, isaac_gains.actuator_groups(table, names)

    def _require_joints(self, profile, runtime):
        """Refuse a profile joint the articulation does not have (it could never be commanded)."""
        have = set(runtime.joint_names())  # what the engine built from the URDF
        missing = [joint.name for joint in profile.joints if joint.name not in have]
        if missing:  # name them all so the profile or the URDF can be fixed in one go
            raise refusal(f"profile joints not in the articulation: {', '.join(missing)}")

    def joint_state(self):
        """Every profile joint in profile order; extra articulation joints stay inside the
        adapter."""
        self._check_ready()
        positions = self._runtime.joint_positions()  # every articulation joint
        return {joint.name: float(positions[joint.name]) for joint in self._profile.joints}

    def set_joint_targets(self, targets):
        """Validate (all or nothing), clip by the profile limits, hold as PD position targets."""
        self._check_ready()
        names = [joint.name for joint in self._profile.joints]  # the only joints a caller may name
        clean = validate_targets(names, targets)  # a bad entry changes nothing
        # the profile clips
        self._runtime.set_position_targets(clip_to_limits(self._profile, clean))

    def step(self, dt):
        """Advance whole physics steps; returns the seconds really advanced (a small dt is carried
        over)."""
        self._check_ready()
        if not math.isfinite(dt) or dt < 0:  # time never runs backwards
            raise ValueError(f"dt must be finite and >= 0, got {dt!r}")
        physics_dt = self._runtime.physics_dt()
        self._owed += dt  # time asked for and not yet simulated
        count = int(self._owed / physics_dt + EPS)  # whole steps that fit
        for _ in range(count):
            self._runtime.step_once()
        # the remainder waits for the next call; sim time grows by exactly what is returned
        advanced = count * physics_dt
        self._owed = max(self._owed - advanced, 0.0)
        self._time += advanced
        return advanced

    def camera_frame(self, name):
        """One rgb8 frame of a mounted camera (Unsupported without mounts, Refused for a bad name
        or a frame of the wrong size)."""
        self.require("camera")  # Unsupported before anything else, even before load_world
        self._check_ready()
        if name not in self._cameras:  # only mounted cameras exist in the engine
            raise refusal(f"unknown camera {name!r}")
        data, width, height = self._runtime.camera_rgb(name)  # raw bytes from the render
        if (width, height) != tuple(self._cameras[name].size_wh) or len(data) != width * height * 3:
            raise refusal(f"camera {name!r}: frame size {width}x{height} ({len(data)} bytes) does "
                          f"not match the mount")
        frame = Frame(data, width, height)
        frame.encoding = "rgb8"  # H*W*3 bytes, the layout robot_agent's CameraFrame uses
        return frame

    def sim_time(self):
        """Simulated seconds since load_world or reset (the sum of what step returned)."""
        self._check_ready()
        return self._time

    def reset(self):
        """Home pose, time 0, no carried time."""
        self._check_ready()
        self._runtime.reset()  # the engine goes back to the default (home) pose and holds it
        self._time, self._owed = 0.0, 0.0

    def is_running(self):
        """False once the Isaac app was closed (for the loop that owns the app)."""
        return not self._closed and self._runtime is not None and self._runtime.is_running()

    def close(self):
        """Close the engine once; a second call changes nothing."""
        if self._closed:  # idempotent
            return
        self._closed = True
        # nothing to close before the app started
        if self._runtime is not None and self._app_started:
            self._runtime.close()
