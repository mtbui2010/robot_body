"""MuJoCoBackend: a SimBackend over a MuJoCo model (position actuators, optional camera).

The engine is imported inside the methods that need it, so importing this module costs nothing
and works without the `mujoco` package; only load_world / step / camera_frame need it.

World: a path to an MJCF file, or a mapping {"mjcf": path, "cameras": {profile name: MJCF name}}.
With no world the profile's `assets["mjcf"]` is used when it has one (a Fact or a plain path).
"""
import math
from collections.abc import Mapping
from pathlib import Path

from .base import SimBackend, clip_to_limits, refusal, validate_targets
from .errors import BackendError, NotLoaded, Unsupported
from .fake import Frame


class RgbFrame(Frame):
    """A camera frame: H*W*3 bytes, one RGB triple per pixel (the layout a brain expects)."""

    encoding = "rgb8"


def _engine():
    """Import the MuJoCo engine on first use (kept lazy on purpose)."""
    import mujoco  # noqa: PLC0415  (lazy: the base package must import without the engine)
    return mujoco


def _unwrap(value):
    """A Fact gives its .value; a plain value stays as it is."""
    return getattr(value, "value", value)


def resolve_world(profile, world):
    """Return (mjcf path, camera name map) from the world argument or the profile assets."""
    cameras = {}  # profile camera name -> MJCF camera name (same name when absent)
    if isinstance(world, Mapping):  # the full form
        cameras = dict(world.get("cameras") or {})
        world = world.get("mjcf")
    if world is None:  # fall back to the profile's assets
        assets = getattr(profile, "assets", None) or {}
        world = _unwrap(assets.get("mjcf")) if isinstance(assets, Mapping) else None
    if world is None:  # nothing says which model to load
        raise refusal("load_world: no mjcf path (world argument or profile.assets['mjcf'])")
    return Path(world), cameras


class MuJoCoBackend(SimBackend):
    """Joints follow their position actuators; step(dt) runs whole physics steps."""

    def __init__(self, with_camera=False):
        # the camera needs an OpenGL context, so it is opt-in
        self.capabilities = frozenset({"physics", "camera"} if with_camera else {"physics"})
        self._model = self._data = None  # the engine objects, set by load_world
        self._profile = None
        self._camera_names = {}  # profile camera name -> MJCF camera name
        self._renderers = {}  # (width, height) -> mujoco.Renderer, created on first frame
        self._qpos_adr = {}  # joint name -> index in data.qpos
        self._actuator = {}  # joint name -> index in data.ctrl (only driven joints)
        self._time = 0.0
        self._closed = False

    # ----- loading -----
    def load_world(self, profile, world=None):
        self._check_closed()
        self.require_profile_needs(profile)  # Unsupported when the profile asks for more
        path, camera_names = resolve_world(profile, world)
        mujoco = _engine()
        if not path.is_file():  # a clear refusal instead of an engine traceback
            raise refusal(f"load_world: mjcf file not found: {path}")
        model = mujoco.MjModel.from_xml_path(str(path))
        self._close_renderers()  # a previous world's renderers are for the old model
        self._model, self._data, self._profile = model, mujoco.MjData(model), profile
        self._camera_names = camera_names
        self._map_joints(mujoco)
        self.reset()

    def _map_joints(self, mujoco):
        """Find each profile joint in the model and the position actuator that drives it."""
        missing = [j.name for j in self._profile.joints
                   if mujoco.mj_name2id(self._model, mujoco.mjtObj.mjOBJ_JOINT, j.name) < 0]
        if missing:  # the profile and the MJCF disagree: name every missing joint
            raise refusal(f"load_world: joints not in the mjcf: {missing}")
        ids = {j.name: self._model.joint(j.name).id for j in self._profile.joints}
        self._qpos_adr = {name: int(self._model.jnt_qposadr[jid]) for name, jid in ids.items()}
        by_joint = {int(self._model.actuator_trnid[a][0]): a for a in range(self._model.nu)}
        self._actuator = {name: by_joint[jid] for name, jid in ids.items() if jid in by_joint}

    # ----- state -----
    def _check_closed(self):
        if self._closed:  # use after close is a caller bug
            raise BackendError("backend is closed")

    def _check_ready(self):
        """Raise if closed or no world is loaded."""
        self._check_closed()
        if self._model is None:  # a world must be loaded before any state call
            raise NotLoaded("call load_world first")

    def joint_state(self):
        self._check_ready()
        # profile order; the position of each joint straight from the engine state
        adr = self._qpos_adr  # joint name -> qpos index
        return {j.name: float(self._data.qpos[adr[j.name]]) for j in self._profile.joints}

    def set_joint_targets(self, targets):
        self._check_ready()
        clean = validate_targets(self._qpos_adr, targets)  # all or nothing
        undriven = [name for name in clean if name not in self._actuator]
        if undriven:  # a joint with no position actuator cannot be commanded
            raise refusal(f"joints with no position actuator in the mjcf: {undriven}")
        for name, value in clip_to_limits(self._profile, clean).items():  # profile limits first
            self._data.ctrl[self._actuator[name]] = value  # the actuator holds it from now on

    # ----- time -----
    def step(self, dt):
        self._check_ready()
        if not math.isfinite(dt) or dt < 0:  # time never runs backwards
            raise ValueError(f"dt must be finite and >= 0, got {dt!r}")
        physics_dt = float(self._model.opt.timestep)
        count = round(dt / physics_dt)  # whole physics steps only
        mujoco = _engine()
        for _ in range(count):
            mujoco.mj_step(self._model, self._data)
        advanced = count * physics_dt  # what really passed, returned to the caller
        self._time += advanced
        return advanced

    def sim_time(self):
        self._check_ready()
        return self._time

    def reset(self):
        self._check_ready()
        mujoco = _engine()
        mujoco.mj_resetData(self._model, self._data)  # velocities, forces and time to zero
        for joint in self._profile.joints:  # every profile joint starts at its home position
            self._data.qpos[self._qpos_adr[joint.name]] = float(joint.home.value)
            if joint.name in self._actuator:  # and its actuator holds that position
                self._data.ctrl[self._actuator[joint.name]] = float(joint.home.value)
        mujoco.mj_forward(self._model, self._data)  # refresh poses from the new qpos
        self._time = 0.0

    # ----- camera -----
    def camera_frame(self, name):
        self.require("camera")  # Unsupported even before load_world
        self._check_ready()
        spec = next((cam for cam in self._profile.cameras if cam.name == name), None)
        if spec is None:
            raise refusal(f"unknown camera {name!r}")
        size = spec.size_wh.value
        if size is None:  # never guess a frame size
            raise Unsupported(f"camera {name!r}: size_wh is unknown in the profile")
        mujoco = _engine()
        mjcf_name = self._camera_names.get(name, name)
        if mujoco.mj_name2id(self._model, mujoco.mjtObj.mjOBJ_CAMERA, mjcf_name) < 0:
            raise refusal(f"camera {name!r}: no camera {mjcf_name!r} in the mjcf")
        width, height = int(size[0]), int(size[1])
        if (width, height) not in self._renderers:  # one renderer per frame size
            self._renderers[(width, height)] = mujoco.Renderer(self._model, height, width)
        renderer = self._renderers[(width, height)]
        renderer.update_scene(self._data, camera=mjcf_name)
        return RgbFrame(renderer.render().tobytes(), width, height)  # H*W*3 uint8

    # ----- close -----
    def _close_renderers(self):
        """Free the GL resources of every renderer."""
        for renderer in self._renderers.values():
            renderer.close()
        self._renderers = {}

    def close(self):
        if not self._closed:  # a second close does nothing
            self._close_renderers()
        self._closed = True
