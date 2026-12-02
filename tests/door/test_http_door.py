"""HttpDoor: the scene/camera HTTP routes served from any backend (no engine, no PIL, localhost only)."""
import base64
import json
import threading
import urllib.error
import urllib.request

import pytest

from robot_body.backend.fake import FakeBackend
from robot_body.door import HttpDoor
from tests.conformance.simple_profile import make_profile

CAMERAS = ["overview", "cam0"]  # the scene lists a camera the profile does not have, like a world camera


class StubScene:
    """World content behind the door: names, cameras and graspable items (raw numbers, unrounded)."""
    name = "bench"
    robot = "demo"

    def camera_names(self):
        return CAMERAS

    def items(self):
        return {"cube": {"mass_kg": 0.12345, "pos": [0.11111, 0.2, 0.33333]}}


class SceneBackend(FakeBackend):
    """A fake with the extra camera the scene lists (the door asks the backend for every scene camera)."""

    def camera_frame(self, name):
        return super().camera_frame("cam0" if name == "overview" else name)


def stub_encode(frame, fmt):
    """Stands for PIL: bytes that name the format and the frame size."""
    return b"%s-%dx%d" % (fmt.encode(), frame.width, frame.height)


@pytest.fixture
def door():
    backend = SceneBackend(with_camera=True)
    backend.load_world(make_profile(with_camera=True))
    backend.step(1.23456)
    server = HttpDoor(backend, StubScene(), encode=stub_encode, port=0)
    server.start()
    yield server
    server.close()


def ask(door, method, path):
    """One request; a 404 is a normal reply. Returns (status, content type, body bytes)."""
    request = urllib.request.Request(f"http://127.0.0.1:{door.port}{path}",
                                     data=b"{}" if method == "POST" else None, method=method)
    try:
        response = urllib.request.urlopen(request, timeout=10)
    except urllib.error.HTTPError as err:
        response = err
    return response.code, response.headers["Content-Type"], response.read()


def test_http_door_health_reports_the_sim_clock_rounded(door):
    status, ctype, body = ask(door, "GET", "/health")
    assert (status, ctype) == (200, "application/json")
    assert body == b'{"ok": true, "scene": "bench", "sim_time": 1.235}'


def test_http_door_scene_lists_cameras_and_rounded_items(door):
    status, _, body = ask(door, "GET", "/scene")
    assert status == 200
    assert body == (b'{"scene": "bench", "robot": "demo", "cameras": ["overview", "cam0"], '
                    b'"items": {"cube": {"mass_kg": 0.123, "pos": [0.111, 0.2, 0.333]}}, '
                    b'"ros_bridge": false}')


def test_http_door_snapshot_defaults_to_the_overview_camera(door):
    assert ask(door, "GET", "/snapshot.png") == (200, "image/png", b"PNG-4x3")
    assert ask(door, "GET", "/snapshot.png?camera=cam0") == (200, "image/png", b"PNG-4x3")


def test_http_door_unknown_camera_is_a_404_with_the_name(door):
    expected = b'{"error": "unknown camera \'nope\'"}'
    assert ask(door, "GET", "/snapshot.png?camera=nope") == (404, "application/json", expected)
    assert ask(door, "POST", "/camera/nope") == (404, "application/json", expected)


def test_http_door_camera_post_returns_a_base64_jpeg_with_the_frame_size(door):
    status, ctype, body = ask(door, "POST", "/camera/cam0")
    reply = json.loads(body)
    assert (status, ctype) == (200, "application/json")
    assert base64.b64decode(reply["rgb"]) == b"JPEG-4x3"
    assert (reply["width"], reply["height"]) == (4, 3)
    assert list(reply) == ["rgb", "width", "height"]  # key order is part of the recorded contract


def test_http_door_other_paths_and_methods_are_404_not_found(door):
    expected = (404, "application/json", b'{"error": "not found"}')
    assert ask(door, "GET", "/nothing") == expected
    assert ask(door, "POST", "/scene") == expected


def test_http_door_listens_on_localhost_by_default(door):
    assert door.host == "127.0.0.1"


def test_http_door_backend_without_camera_capability_is_501(door):
    bare = FakeBackend()  # physics only: camera_frame raises Unsupported
    bare.load_world(make_profile())
    other = HttpDoor(bare, StubScene(), encode=stub_encode, port=0)
    other.start()
    try:
        status, _, body = ask(other, "POST", "/camera/cam0")
    finally:
        other.close()
    assert status == 501 and "capability" in json.loads(body)["error"]


def test_http_door_holds_the_shared_lock_while_it_reads_the_backend():
    seen = []
    lock = threading.Lock()

    class Probe(SceneBackend):
        def sim_time(self):
            seen.append(lock.locked())  # True when the door took the lock before reading
            return super().sim_time()

    backend = Probe(with_camera=True)
    backend.load_world(make_profile(with_camera=True))
    server = HttpDoor(backend, StubScene(), lock=lock, encode=stub_encode, port=0)
    server.start()
    try:
        ask(server, "GET", "/health")
    finally:
        server.close()
    assert seen == [True]


def test_http_door_close_stops_serving(door):
    port = door.port
    door.close()
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(f"http://127.0.0.1:{port}/health", timeout=2)
