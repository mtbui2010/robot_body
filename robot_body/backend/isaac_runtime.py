"""The Isaac Lab side of IsaacBackend: the only module that touches the engine (imported lazily,
inside methods).

UNPROVEN here: this stream has no Isaac. The calls follow the working Isaac code of the first robot
repo (issac_view.py, a real Isaac run) and the Isaac Lab docs page named at each step; the first
real run is the robot repo's adoption step. Tests replace this class by a fake with the same methods
(tests/isaac/fake_runtime.py).
"""
import importlib
import sys
from pathlib import Path

from .isaac_pose import urdf_limits

# NVIDIA's module prefix: current releases first, then the one before 2.0
PREFIXES = ("isaaclab", "omni.isaac.lab")
# the Kit extension that carries ROS 2 (the contract itself is served elsewhere)
ROS_EXTENSION = "isaacsim.ros2.bridge"
PRIM_PATH = "/World/robot"  # where the articulation is spawned
PHYSICS_DT = 1.0 / 120.0  # the simulation step of the working Isaac service


class IsaacLabRuntime:
    """One Isaac Lab app, one simulation context, one articulation."""

    def __init__(self, extensions=(ROS_EXTENSION,)):
        self.extensions = tuple(extensions)  # Kit extensions to switch on after the app starts
        # everything the engine owns is created later, by start_app and build_world
        self.prefix = self.app = self.sim = self.robot = self.target = None
        self.cameras = {}  # {name: Camera} once build_world got mounts

    def start_app(self, headless, enable_cameras=False):
        """Docs 'Launching the simulator' (AppLauncher): must run before any other Isaac import.
        Cameras need the renderer switched on at launch (`enable_cameras`)."""
        launch = {"headless": headless}  # only the options this call needs
        if enable_cameras:  # the default launch keeps the lighter no-render path
            launch["enable_cameras"] = True
        for prefix in PREFIXES:
            try:
                app_module = importlib.import_module(prefix + ".app")
            except ImportError:
                continue  # try the older prefix
            # the app is started once; its loop belongs to the caller
            self.prefix, self.app = prefix, app_module.AppLauncher(**launch).app
            break
        else:
            names = ", ".join(p + ".app" for p in PREFIXES)
            raise ImportError(f"none of {names} imports: use the python of the Isaac environment")
        # Isaac Lab 3.0: switch a Kit extension on a running app
        enable = importlib.import_module(self.prefix + ".sim.utils.extensions").enable_extension
        for extension in self.extensions:
            enable(extension)

    def read_limits(self, urdf):
        """{joint: (lower, upper)} of the URDF (pure python)."""
        return urdf_limits(urdf)  # no engine needed for this

    def build_world(self, urdf, out_dir, home, groups, cameras=None):
        """Convert the URDF to USD, spawn it with the default pose `home` and the actuator
        `groups`, hold home. `cameras` ({name: CameraMount}) are spawned on their links."""
        usd = self._convert(Path(urdf), Path(out_dir) / "usd")
        # the Isaac Lab modules exist only after the app started
        sim_utils = importlib.import_module(self.prefix + ".sim")
        assets = importlib.import_module(self.prefix + ".assets")
        actuators = importlib.import_module(self.prefix + ".actuators")
        self.sim = sim_utils.SimulationContext(sim_utils.SimulationCfg(dt=PHYSICS_DT))
        # ground and light, as in the Isaac Lab spawning tutorial
        for path, cfg in (("/World/ground", sim_utils.GroundPlaneCfg()),
                          ("/World/light", sim_utils.DomeLightCfg(intensity=2000.0))):
            cfg.func(path, cfg)
        # one implicit PD actuator per group; the default pose must lie inside the joint limits
        implicit = {name: actuators.ImplicitActuatorCfg(**kwargs)
                    for name, kwargs in groups.items()}
        init = assets.ArticulationCfg.InitialStateCfg(joint_pos=dict(home))
        spawn = sim_utils.UsdFileCfg(usd_path=usd)  # the converted robot file
        self.robot = assets.Articulation(assets.ArticulationCfg(
            prim_path=PRIM_PATH, spawn=spawn, init_state=init, actuators=implicit))
        if cameras:  # sensors must exist before sim.reset() so it initialises them
            from .isaac_runtime_camera import spawn_cameras
            self.cameras = spawn_cameras(self.prefix, PRIM_PATH, cameras)
        self.sim.reset()  # builds the physics views; the articulation exists after this
        self._reset_target()  # PD target = home pose until commanded (the target is 0 otherwise)

    def camera_rgb(self, name):
        """(rgb bytes, width, height) of a camera spawned by build_world."""
        from .isaac_runtime_camera import read_rgb
        return read_rgb(self.cameras[name], self.sim.get_physics_dt())

    def _convert(self, urdf, usd_dir):
        """Docs 'Importing a New Asset' (UrdfConverter): URDF to a fixed-base USD."""
        converters = importlib.import_module(self.prefix + ".sim.converters")
        cfg = converters.UrdfConverterCfg(
            asset_path=str(urdf), usd_dir=str(usd_dir), usd_file_name=urdf.stem + ".usd",
            fix_base=True, force_usd_conversion=True)
        return converters.UrdfConverter(cfg).usd_path  # the path of the converted file

    @staticmethod
    def _torch(array):
        """The torch tensor of an Isaac Lab array (3.x wraps arrays in a ProxyArray with .torch)."""
        return getattr(array, "torch", array)  # older releases give the tensor itself

    def _reset_target(self):
        """The target tensor becomes the default (home) pose and is sent to the drive."""
        # the full tensor we edit and resend
        self.target = self._torch(self.robot.data.default_joint_pos).clone()
        self._send_target()

    def _send_target(self):
        """Hand the target tensor to the PD drive (Isaac Lab 3.0 API, else the older one)."""
        command = getattr(getattr(self.robot, "actuators", None), "target_command", None)
        if command is not None:  # Isaac Lab 3.0
            command.set_position_index(value=self.target)
        else:
            self.robot.set_joint_position_target(self.target)

    def joint_names(self):
        """Every articulation joint name, in the engine's order."""
        return list(self.robot.joint_names)

    def joint_positions(self):
        """{articulation joint: position} of environment 0."""
        # one row per environment; we run one
        positions = self._torch(self.robot.data.joint_pos)[0].tolist()
        return dict(zip(self.robot.joint_names, positions))

    def set_position_targets(self, targets):
        """Edit the named entries of the target tensor and resend it (unnamed joints keep their
        target)."""
        # tensor column of each joint
        column = {name: i for i, name in enumerate(self.robot.joint_names)}
        for name, value in targets.items():
            self.target[0, column[name]] = value
        self._send_target()

    def physics_dt(self):
        """Seconds of one physics step."""
        return self.sim.get_physics_dt()

    def step_once(self):
        """One physics step: PD targets to the physics, step, read back."""
        self.robot.write_data_to_sim()  # the targets reach the physics before each step
        self.sim.step()
        self.robot.update(self.sim.get_physics_dt())

    def reset(self):
        """Back to the initial state (default pose, zero velocity) and hold the home pose again."""
        self.sim.reset()  # restores the initial state of every articulation
        self.robot.reset()
        self._reset_target()  # the old targets would pull the joints away again

    def is_running(self):
        """False once the app was closed (a window closed by the user)."""
        return self.app is not None and self.app.is_running()

    def close(self):
        """Close the app (the Kit loop ends); safe before start."""
        if self.app is not None:  # a second close does nothing
            self.app.close()
            self.app = None
        sys.stdout.flush()  # Kit prints late: flush so the log order is true
