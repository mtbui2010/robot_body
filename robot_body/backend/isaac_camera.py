"""Where a camera sits on the robot in Isaac: the mount data and the pinhole numbers (pure python).

The robot repo owns the mount values (the profile names a camera and its topic, not its pose in the
engine). The pose is in the ROS optical convention (+Z forward, +X right, +Y down), quaternion
(x, y, z, w), in the frame of the articulation link the camera rides on.
"""
import math
from dataclasses import dataclass

APERTURE_MM = 20.955  # Isaac Lab's default horizontal aperture; focal length is derived from it
NORM_SLACK = 1e-3  # how far from unit length a quaternion may be before it is refused


@dataclass(frozen=True)
class CameraMount:
    """One camera: its link, pose on that link, pixel size and focal lengths in pixels."""

    link: str  # articulation link name (the camera prim becomes its child)
    pos: tuple  # (x, y, z) m in the link frame
    quat_xyzw: tuple  # ROS-optical frame orientation in the link frame
    size_wh: tuple  # (width, height) pixels
    focal_px: tuple  # (fx, fy) pixels; the principal point is taken at the image centre

    def __post_init__(self):
        """Refuse a mount the engine could not render with (no guessing a replacement)."""
        if not self.link:  # the camera must hang on a named link
            raise ValueError("camera mount: link is empty")
        if len(self.pos) != 3:  # a position is three numbers
            raise ValueError(f"camera mount: pos needs 3 numbers, got {self.pos!r}")
        if len(self.quat_xyzw) != 4 or abs(math.hypot(*self.quat_xyzw) - 1.0) > NORM_SLACK:
            raise ValueError(f"camera mount: quat_xyzw must be 4 numbers of unit length, "
                             f"got {self.quat_xyzw!r}")
        if len(self.size_wh) != 2 or min(self.size_wh) <= 0:  # pixels are whole and positive
            raise ValueError(f"camera mount: size_wh must be 2 positive numbers: {self.size_wh!r}")
        if len(self.focal_px) != 2 or min(self.focal_px) <= 0:  # a zero focal length is no camera
            raise ValueError(f"camera mount: focal_px must be two positive numbers: "
                             f"{self.focal_px!r}")


def pinhole_params(mount, aperture_mm=APERTURE_MM):
    """(focal_length_mm, horizontal_aperture_mm) giving the mount's fx for its image width."""
    width = mount.size_wh[0]
    focal_mm = mount.focal_px[0] * aperture_mm / width  # fx[px] = focal[mm] * width / aperture[mm]
    return focal_mm, aperture_mm
