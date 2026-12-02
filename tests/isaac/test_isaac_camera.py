"""IsaacBackend camera capability through a fake runtime (stage 2b): mounts, frames, no engine."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).parent))  # fake_runtime.py lives beside this file
from fake_runtime import FakeCameraRuntime, FakeRuntime  # noqa: E402

sys.path.insert(0, str(Path(__file__).parents[1] / "conformance"))  # the shared stand-in profile
from simple_profile import make_profile  # noqa: E402

from robot_body.backend import NotLoaded, Refused, Unsupported  # noqa: E402
from robot_body.backend.isaac import CameraMount, IsaacBackend  # noqa: E402

NAMES = ("tail", "elbow", "pan", "lift")
LIMITS = {"lift": (0.1, 0.6), "pan": (-1.5, 1.5), "elbow": (-2.0, 2.0)}
MOUNT = CameraMount(link="elbow_link", pos=(0.1, 0.0, 0.2), quat_xyzw=(0.5, -0.5, 0.5, 0.5),
                    size_wh=(4, 3), focal_px=(3.0, 3.0))


def make(cameras=None):
    """(backend, runtime) with the camera-capable fake runtime."""
    runtime = FakeCameraRuntime(NAMES, LIMITS)
    return IsaacBackend("robot.urdf", "/tmp/out", runtime=runtime, cameras=cameras), runtime


def test_isaac_camera_a_mount_adds_the_camera_capability():
    backend, _ = make({"cam0": MOUNT})
    assert backend.capabilities == frozenset({"physics", "camera"})


def test_isaac_camera_without_mounts_the_capability_set_is_unchanged():
    backend, _ = make()
    assert backend.capabilities == frozenset({"physics"})
    with pytest.raises(Unsupported):
        backend.camera_frame("cam0")


def test_isaac_camera_the_app_starts_with_cameras_enabled_and_the_world_gets_the_mounts():
    backend, runtime = make({"cam0": MOUNT})
    backend.load_world(make_profile(with_camera=True))
    calls = dict(runtime.calls)
    assert calls["start_app"] == (True, True)  # headless, enable_cameras
    assert calls["build_world"]["cameras"] == {"cam0": MOUNT}


def test_isaac_camera_without_mounts_the_runtime_is_called_as_before():
    runtime = FakeRuntime(NAMES, LIMITS)  # the old fake knows no camera argument
    backend = IsaacBackend("robot.urdf", "/tmp/out", runtime=runtime)
    backend.load_world(make_profile())
    assert dict(runtime.calls)["start_app"] is True  # headless only


def test_isaac_camera_frame_is_rgb8_with_the_mount_size():
    backend, _ = make({"cam0": MOUNT})
    backend.load_world(make_profile(with_camera=True))
    frame = backend.camera_frame("cam0")
    assert (frame.width, frame.height, frame.encoding) == (4, 3, "rgb8")
    assert len(frame) == 4 * 3 * 3 and any(frame)  # a real frame, not all zeros


def test_isaac_camera_unknown_name_is_refused_and_before_load_is_not_loaded():
    backend, _ = make({"cam0": MOUNT})
    with pytest.raises(NotLoaded):
        backend.camera_frame("cam0")
    backend.load_world(make_profile(with_camera=True))
    with pytest.raises(Refused, match="nope"):
        backend.camera_frame("nope")


def test_isaac_camera_a_runtime_that_returns_the_wrong_size_is_refused():
    backend, runtime = make({"cam0": MOUNT})
    backend.load_world(make_profile(with_camera=True))
    runtime.frame_bytes = b"\x01" * 5  # not 4*3*3
    with pytest.raises(Refused, match="size"):
        backend.camera_frame("cam0")


@pytest.mark.parametrize("bad", [
    {"size_wh": (0, 3)}, {"size_wh": (4, -1)}, {"focal_px": (0.0, 3.0)},
    {"quat_xyzw": (0.0, 0.0, 0.0, 0.0)}, {"quat_xyzw": (1.0, 0.0, 0.0)}, {"link": ""},
])
def test_isaac_camera_a_bad_mount_is_refused_at_construction(bad):
    fields = dict(link="elbow_link", pos=(0, 0, 0), quat_xyzw=(0, 0, 0, 1), size_wh=(4, 3),
                  focal_px=(3.0, 3.0))
    fields.update(bad)
    with pytest.raises(ValueError):
        CameraMount(**fields)


def test_isaac_camera_pinhole_numbers_give_back_the_mount_focal_length_in_pixels():
    from robot_body.backend.isaac_camera import pinhole_params
    mount = CameraMount("link", (0, 0, 0), (0, 0, 0, 1), (1280, 720), (746.145, 746.018))
    focal, aperture = pinhole_params(mount)
    assert focal / aperture * 1280 == pytest.approx(746.145)  # fx = focal / aperture * width
