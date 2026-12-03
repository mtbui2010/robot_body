"""HttpDoor motion routes with a fake provider: replies, refusals, a door lock kept free."""
import json
import socket
import threading
import urllib.error
import urllib.request

import pytest

from robot_body.door import HttpDoor
from tests.door.test_http_door import SceneBackend, StubScene, stub_encode
from tests.conformance.simple_profile import make_profile

JOINTS = {"j1": 0.25, "j2": -0.5}  # what the fake reports
POSITION = [0.1, 0.2, 0.3]
QUATERNION = [0.0, 0.0, 0.0, 1.0]
JSON_TYPE = "application/json"


class FakeMotion:
    """A motion provider that records its calls; `lock` is the door lock it checks is free."""

    def __init__(self):
        self.calls = []  # (method, args) of every command
        self.lock = threading.Lock()  # given to the door as its physics lock
        self.lock_was_held = []  # one entry per provider call
        self.result = {"success": True, "status": "done", "message": "", "final": {"j1": 0.25}}

    def _seen(self, *call):
        self.lock_was_held.append(self.lock.locked())
        if call:
            self.calls.append(call)

    def joint_state(self):
        self._seen()
        return dict(JOINTS)

    def tool_pose(self, arm):
        self._seen()
        if arm != "left":
            raise ValueError(f"unknown arm {arm!r}")
        return {"position": tuple(POSITION), "quaternion": tuple(QUATERNION)}

    def move_joints(self, targets, speed_scale):
        self._seen("move_joints", targets, speed_scale)
        if "nope" in targets:
            raise ValueError("unknown joint 'nope'")
        return self.result

    def move_cartesian(self, arm, position, quaternion, speed_scale):
        self._seen("move_cartesian", arm, position, quaternion, speed_scale)
        return self.result


def make_door(**kwargs):
    """A door over the stub scene; the caller closes it."""
    backend = SceneBackend(with_camera=True)
    backend.load_world(make_profile(with_camera=True))
    return HttpDoor(backend, StubScene(), encode=stub_encode, port=0, **kwargs)


@pytest.fixture(scope="module")
def running_door():
    """One served door for the module: closing a served door costs half a second."""
    server = make_door(motion=FakeMotion())
    server.start()
    yield server
    server.close()


@pytest.fixture
def motion():
    return FakeMotion()


@pytest.fixture
def door(running_door, motion):
    """The served door with a fresh provider and its lock; the door reads both per request."""
    running_door.motion, running_door.lock = motion, motion.lock
    return running_door


def ask(door, method, path, body=None, content_type=JSON_TYPE, headers=None):
    """One request; an error status is a normal reply. Returns (status, headers, JSON or None)."""
    if body is not None and not isinstance(body, str):
        body = json.dumps(body)  # a str is sent as it is, to send what is not JSON
    data = None if body is None else body.encode()
    url = f"http://127.0.0.1:{door.port}{path}"
    request = urllib.request.Request(url, data=data, method=method, headers=dict(headers or {}))
    if content_type and data is not None:
        request.add_header("Content-Type", content_type)
    try:
        response = urllib.request.urlopen(request, timeout=5)
    except urllib.error.HTTPError as err:
        response = err
    raw = response.read()
    is_json = response.headers["Content-Type"] == JSON_TYPE
    return response.code, response.headers, json.loads(raw) if is_json else None


def joints_body(**changes):
    return {"targets": {"j1": 0.1}, "speed_scale": 0.5, **changes}


def cartesian_body(**changes):
    pose = {"position": POSITION, "quaternion": QUATERNION}
    return {"arm": "left", **pose, "speed_scale": 0.5, **changes}


# --- reads ---

def test_joint_states_reports_every_joint_of_the_provider(door):
    status, _, reply = ask(door, "GET", "/joint_states")
    assert (status, reply) == (200, {"joints": JOINTS})


def test_tool_pose_names_the_arm_and_the_base_frame(door):
    status, _, reply = ask(door, "GET", "/tool_pose?arm=left")
    assert status == 200
    assert reply == {"arm": "left", "frame": "base", "position": POSITION, "quaternion": QUATERNION}


@pytest.mark.parametrize("path", ["/tool_pose", "/tool_pose?arm=", "/tool_pose?arm=third"])
def test_tool_pose_without_a_known_arm_is_400(door, path):
    status, _, reply = ask(door, "GET", path)
    assert status == 400 and "arm" in reply["error"]


# --- commands ---

def test_move_joints_hands_targets_to_the_provider_and_returns_its_result(door, motion):
    status, _, reply = ask(door, "POST", "/move_joints", joints_body())
    assert (status, reply) == (200, motion.result)
    assert motion.calls == [("move_joints", {"j1": 0.1}, 0.5)]


def test_move_cartesian_hands_the_pose_to_the_provider(door, motion):
    status, _, reply = ask(door, "POST", "/move_cartesian", cartesian_body())
    assert (status, reply) == (200, motion.result)
    assert motion.calls == [("move_cartesian", "left", POSITION, QUATERNION, 0.5)]


def test_unreachable_pose_is_a_200_with_success_false(door, motion):
    motion.result = {"success": False, "status": "unreachable", "message": "no IK", "final": {}}
    status, _, reply = ask(door, "POST", "/move_cartesian", cartesian_body())
    assert (status, reply) == (200, motion.result)


def test_speed_scale_defaults_to_one(door, motion):
    ask(door, "POST", "/move_joints", {"targets": {"j1": 0}})
    assert motion.calls == [("move_joints", {"j1": 0.0}, 1.0)]


def test_content_type_may_carry_a_charset(door, motion):
    with_charset = f"{JSON_TYPE}; charset=utf-8"
    status, _, _ = ask(door, "POST", "/move_joints", joints_body(), with_charset)
    assert status == 200 and len(motion.calls) == 1


# --- refusals: nothing may reach the provider ---

@pytest.mark.parametrize("content_type", ["text/plain", "application/x-www-form-urlencoded",
                                          "multipart/form-data", None])
@pytest.mark.parametrize("path, body", [("/move_joints", joints_body()),
                                        ("/move_cartesian", cartesian_body())])
def test_command_without_json_content_type_is_refused(door, motion, path, body, content_type):
    # urllib fills in a form content type when none is given: both are not JSON
    status, _, reply = ask(door, "POST", path, body, content_type)
    assert status == 415 and "application/json" in reply["error"]
    assert motion.calls == []


@pytest.mark.parametrize("number", ["NaN", "Infinity", "-Infinity", "1e999", "1" + "0" * 400])
@pytest.mark.parametrize("path, template", [
    ("/move_joints", '{"targets": {"j1": %s}}'),
    ("/move_joints", '{"targets": {"j1": 0}, "speed_scale": %s}'),
    ("/move_cartesian", '{"arm": "left", "position": [0, %s, 0], "quaternion": [0, 0, 0, 1]}'),
    ("/move_cartesian", '{"arm": "left", "position": [0, 0, 0], "quaternion": [0, 0, 0, %s]}'),
])
def test_non_finite_numbers_are_400(door, motion, path, template, number):
    status, _, reply = ask(door, "POST", path, template % number)
    assert status == 400 and reply["error"]
    assert motion.calls == []


@pytest.mark.parametrize("speed", [0, -0.5, 1.01, "0.5", True, None])
def test_speed_scale_outside_zero_to_one_is_400(door, motion, speed):
    status, _, reply = ask(door, "POST", "/move_joints", joints_body(speed_scale=speed))
    assert status == 400 and "speed_scale" in reply["error"]
    assert motion.calls == []


@pytest.mark.parametrize("path, body", [
    ("/move_joints", "not json"),
    ("/move_joints", ""),
    ("/move_joints", "[1, 2]"),
    ("/move_joints", "[" * 5000),
    ("/move_joints", {}),
    ("/move_joints", {"targets": [0.1]}),
    ("/move_joints", {"targets": {"j1": "0.1"}}),
    ("/move_joints", {"targets": {"j1": False}}),
    ("/move_joints", {"targets": {"j1": 0.1}, "speed": 0.2}),  # a typo must not move at full speed
    ("/move_cartesian", {"position": POSITION, "quaternion": QUATERNION}),
    ("/move_cartesian", cartesian_body(arm=1)),
    ("/move_cartesian", cartesian_body(position=[0, 0])),
    ("/move_cartesian", cartesian_body(quaternion=[0, 0, 1])),
    ("/move_cartesian", cartesian_body(position="000")),
])
def test_malformed_command_is_400(door, motion, path, body):
    status, _, reply = ask(door, "POST", path, body)
    assert status == 400 and reply["error"]
    assert motion.calls == []


def test_oversized_command_is_413(door, motion):
    status, _, reply = ask(door, "POST", "/move_joints", '{"targets": {}}' + " " * 70_000)
    assert status == 413 and reply["error"]
    assert motion.calls == []


@pytest.mark.parametrize("length", ["abc", "-1"])
def test_bad_content_length_is_400(door, motion, length):
    with socket.create_connection(("127.0.0.1", door.port), timeout=5) as client:
        client.sendall(f"POST /move_joints HTTP/1.0\r\nContent-Type: {JSON_TYPE}\r\n"
                       f"Content-Length: {length}\r\n\r\n".encode())
        reply = client.makefile("rb").read()
    assert reply.split()[1] == b"400"
    assert motion.calls == []


def test_provider_value_error_is_400_with_its_message(door):
    status, _, reply = ask(door, "POST", "/move_joints", joints_body(targets={"nope": 0.0}))
    assert (status, reply) == (400, {"error": "unknown joint 'nope'"})


def test_provider_failure_is_500_with_an_error_body(door, motion):
    def broken():
        raise RuntimeError("physics died")

    motion.joint_state = broken
    status, _, reply = ask(door, "GET", "/joint_states")
    assert status == 500 and "physics died" in reply["error"]


def test_browser_preflight_gets_no_cross_origin_permission(door):
    status, headers, _ = ask(door, "OPTIONS", "/move_joints", content_type=None,
                             headers={"Origin": "http://elsewhere.example"})
    assert status >= 400
    assert not [name for name in headers if name.lower().startswith("access-control-")]


# --- the lock ---

def test_provider_is_called_without_the_door_lock(door, motion):
    ask(door, "GET", "/joint_states")
    ask(door, "GET", "/tool_pose?arm=left")
    ask(door, "POST", "/move_joints", joints_body())
    ask(door, "POST", "/move_cartesian", cartesian_body())
    assert motion.lock_was_held == [False, False, False, False]


def test_a_running_move_does_not_block_the_other_routes(door, motion):
    started, finish = threading.Event(), threading.Event()

    def slow_move(targets, speed_scale):
        started.set()
        finish.wait(10)
        return motion.result

    motion.move_joints = slow_move
    mover = threading.Thread(target=ask, args=(door, "POST", "/move_joints", joints_body()))
    mover.start()
    try:
        assert started.wait(5)
        assert ask(door, "GET", "/health")[0] == 200
        assert ask(door, "GET", "/joint_states")[0] == 200
    finally:
        finish.set()
        mover.join(10)


# --- without a provider, and who may reach the door ---

@pytest.mark.parametrize("method, path", [("GET", "/joint_states"), ("GET", "/tool_pose?arm=left"),
                                          ("POST", "/move_joints"), ("POST", "/move_cartesian")])
def test_without_a_provider_the_motion_paths_do_not_exist(method, path):
    server = make_door()
    server.start()
    try:
        status, _, reply = ask(server, method, path, {} if method == "POST" else None)
    finally:
        server.close()
    assert (status, reply) == (404, {"error": "not found"})


def free_port():
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


@pytest.mark.parametrize("host", ["0.0.0.0", ""])
def test_motion_on_a_non_loopback_host_is_refused_and_frees_the_port(host):
    port = free_port()
    backend = SceneBackend(with_camera=True)
    with pytest.raises(ValueError, match="allow_remote_motion"):
        HttpDoor(backend, StubScene(), host=host, port=port, motion=FakeMotion())
    HttpDoor(backend, StubScene(), host="127.0.0.1", port=port).close()  # the port is free again


@pytest.mark.parametrize("kwargs", [
    {"host": "0.0.0.0", "motion": FakeMotion(), "allow_remote_motion": True},
    {"host": "0.0.0.0"},  # scene and camera routes alone stay as before
    {"host": "localhost", "motion": FakeMotion()},
])
def test_remote_door_needs_the_opt_in_only_for_motion(kwargs):
    HttpDoor(SceneBackend(), StubScene(), port=0, **kwargs).close()
