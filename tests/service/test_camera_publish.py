"""The core publishes camera frames on a sim-time grid through the RosPort (no ROS)."""
import dataclasses
from pathlib import Path

import pytest

from robot_body.backend.fake import FakeBackend
from robot_body.profile import Fact, load_profile
from robot_body.service import CameraFeed, ServiceCore

FIXTURES = Path(__file__).resolve().parents[1] / "fixtures" / "profiles"
DT = 1.0 / 120.0


class ImageRos:
    """A RosPort stand-in that records images."""

    def __init__(self):
        self.images = []  # (topic, frame_id, width, height, encoding, size of data, stamp)

    def publish_joint_state(self, names, positions, stamp):
        pass

    def poll_servo(self):
        return None

    def publish_image(self, topic, frame_id, width, height, encoding, data, stamp):
        self.images.append((topic, frame_id, width, height, encoding, len(data), stamp))

    def close(self):
        pass


@pytest.fixture
def profile():
    """The kcare fixture with a known frame size on the first camera."""
    base = load_profile(FIXTURES / "kcare.yaml")
    sized = dataclasses.replace(base.cameras[0], size_wh=Fact((8, 6), "assumed", "test"))
    return dataclasses.replace(base, cameras=(sized,) + base.cameras[1:])


def make(profile, **args):
    backend = FakeBackend(with_camera=True)
    backend.load_world(profile)
    ros = ImageRos()
    feed = CameraFeed("femto_color", "/femto/color/image_raw", "femto_color_optical_frame")
    return ServiceCore(backend, ros, profile, cameras=[feed], **args), ros


def test_camera_publish_frames_come_at_the_camera_rate_of_sim_time(profile):
    core, ros = make(profile, camera_hz=5.0)
    for _ in range(120):  # one sim second
        core.tick(DT)
    assert len(ros.images) in (5, 6)  # 5 Hz grid: t = 0, 0.2, ..., 0.8 (and maybe 1.0)
    stamps = [image[-1] for image in ros.images]
    assert stamps == sorted(stamps) and stamps[0] == pytest.approx(DT)


def test_camera_publish_message_fields_follow_the_frame_and_the_feed(profile):
    core, ros = make(profile)
    core.tick(DT)
    topic, frame_id, width, height, encoding, size, _ = ros.images[0]
    assert (topic, frame_id) == ("/femto/color/image_raw", "femto_color_optical_frame")
    assert (width, height, encoding, size) == (8, 6, "gray8", 48)


def test_camera_publish_a_port_without_publish_image_is_not_called(profile):
    backend = FakeBackend(with_camera=True)
    backend.load_world(profile)

    class Bare:  # the old RosPort shape: no publish_image
        def publish_joint_state(self, *a):
            pass

        def poll_servo(self):
            return None

        def close(self):
            pass

    feed = CameraFeed("femto_color", "/femto/color/image_raw", "frame")
    ServiceCore(backend, Bare(), profile, cameras=[feed]).tick(DT)  # must not raise


def test_camera_publish_unsupported_camera_is_reported_once_not_every_tick(profile):
    backend = FakeBackend(with_camera=False)  # physics only
    nocam = dataclasses.replace(profile, capabilities=frozenset())
    backend.load_world(nocam)
    ros = ImageRos()
    feed = CameraFeed("femto_color", "/femto/color/image_raw", "frame")
    core = ServiceCore(backend, ros, nocam, cameras=[feed])
    for _ in range(3):
        core.tick(DT)
    assert ros.images == [] and core.camera_errors == 1  # one error recorded, the loop goes on
