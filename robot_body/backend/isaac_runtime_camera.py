"""The Isaac Lab camera calls of IsaacLabRuntime (engine modules are imported inside functions).

UNPROVEN until a real run: written from the Isaac Lab 3.0 sources in the robot repo's container
(isaaclab/sensors/camera/camera_cfg.py: `CameraCfg`, `OffsetCfg(pos, rot xyzw, convention)`,
`Camera.update`, `Camera.data.output["rgb"]`). Older releases use (w, x, y, z) for `rot` and
TiledCamera; both differences are handled by `_offset_rot` and `_camera_classes`.
"""
import importlib
import importlib.metadata as metadata

from .isaac_camera import pinhole_params


def _camera_classes(sensors):
    """(Camera class, config class): the plain Camera of 3.0, else the older TiledCamera."""
    if hasattr(sensors, "Camera") and hasattr(sensors, "CameraCfg"):  # 3.0 batches inside Camera
        return sensors.Camera, sensors.CameraCfg
    return sensors.TiledCamera, sensors.TiledCameraCfg  # releases before the merge


def _offset_rot(quat_xyzw):
    """The offset quaternion in the order of the installed release: xyzw from 3.0, else wxyz."""
    major = int(metadata.version("isaaclab").split(".")[0])  # the package version, e.g. 3.0.0
    x, y, z, w = quat_xyzw
    return tuple(quat_xyzw) if major >= 3 else (w, x, y, z)


def link_prim_path(stage, root, link):
    """The USD path of the prim named `link` under `root` (the converted URDF's link prim)."""
    for prim in stage.Traverse():  # links are prims below the articulation root
        path = str(prim.GetPath())
        if prim.GetName() == link and path.startswith(root + "/"):
            return path
    raise LookupError(f"no prim named {link!r} under {root}: the URDF link was merged or renamed")


def spawn_cameras(prefix, root, cameras):
    """Create one camera per mount on its link; returns {name: Camera}. Call before sim.reset()."""
    sim_utils = importlib.import_module(prefix + ".sim")
    sensors = importlib.import_module(prefix + ".sensors")
    camera_class, config_class = _camera_classes(sensors)
    stage = sim_utils.get_current_stage()  # the stage the robot was just spawned into
    made = {}
    for name, mount in cameras.items():
        focal, aperture = pinhole_params(mount)  # fx and the image width fix the field of view
        offset = config_class.OffsetCfg(pos=tuple(mount.pos), rot=_offset_rot(mount.quat_xyzw),
                                        convention="ros")  # the mount is in the optical frame
        config = config_class(
            prim_path=f"{link_prim_path(stage, root, mount.link)}/{name}", update_period=0.0,
            width=int(mount.size_wh[0]), height=int(mount.size_wh[1]), data_types=["rgb"],
            spawn=sim_utils.PinholeCameraCfg(focal_length=focal, horizontal_aperture=aperture,
                                             clipping_range=(0.05, 20.0)), offset=offset)
        made[name] = camera_class(config)
    return made


def read_rgb(camera, dt):
    """(rgb bytes, width, height) of environment 0 after a fresh render."""
    camera.update(dt, force_recompute=True)  # render now, not on the camera's own period
    image = camera.data.output["rgb"]  # (envs, H, W, 3 or 4) uint8, maybe a ProxyArray
    tensor = getattr(image, "torch", image)  # 3.x wraps arrays; older releases give a tensor
    frame = tensor[0, :, :, :3].contiguous().cpu().numpy()  # drop an alpha channel if any
    height, width = frame.shape[0], frame.shape[1]
    return frame.tobytes(), width, height
