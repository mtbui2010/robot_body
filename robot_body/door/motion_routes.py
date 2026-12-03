"""Motion routes of the HttpDoor: joint state, tool pose and two moves, served from a provider.

Each reply function takes plain data and returns (reply object, status code); the door does the HTTP
(docs/http_door.md). The provider is thread-safe: nothing here takes the door lock, because a move
blocks while the physics steps under that lock. Switched off by building the door without `motion`.

Provider: joint_state(), tool_pose(arm), move_joints(targets, speed_scale),
move_cartesian(arm, position, quaternion, speed_scale); bad input raises ValueError (400).
Optional: joint_commands() -> {joint: commanded target} of the joints at rest, or None.
"""
import json
import math
import traceback
from urllib.parse import parse_qs

# the read routes; the command routes are the keys of COMMANDS at the end
JOINT_STATES = "/joint_states"
TOOL_POSE = "/tool_pose"
GET_ROUTES = (JOINT_STATES, TOOL_POSE)
JSON_TYPE = "application/json"  # a web page cannot send this cross-origin without a preflight
MAX_BODY_BYTES = 64 * 1024  # far above any command; a bigger body is not one
MAX_DRAIN_BYTES = 1024 * 1024  # how much of a too-big body is read so the client sees the reply


class Refused(Exception):
    """A request refused with a status code other than the 400 of a ValueError."""

    def __init__(self, code, message):
        super().__init__(message)
        self.code = code


def _guarded(answer):
    """Run `answer()` and turn what it raises into an {"error"} reply."""
    # every failure becomes a reply, never a dropped connection
    try:
        return answer(), 200
    except Refused as err:
        return {"error": str(err)}, err.code
    except ValueError as err:  # bad input, found here or by the provider
        return {"error": str(err)}, 400
    except Exception as err:  # noqa: BLE001  (a provider failure must still be a reply)
        traceback.print_exc()  # the operator needs the trace; the client gets one line
        return {"error": f"{type(err).__name__}: {err}"}, 500


def get_reply(provider, path, query):
    """Answer GET /joint_states or GET /tool_pose?arm=N."""
    # the door only sends the two GET_ROUTES here
    if path == JOINT_STATES:
        return _guarded(lambda: _joint_states(provider))
    return _guarded(lambda: _tool_pose(provider, query))


def _joint_states(provider):
    reply = {"joints": _floats(provider.joint_state())}
    # optional: what the resting joints were told to go to (the evidence for a stopped gripper)
    read = getattr(provider, "joint_commands", None)
    commands = read() if read else None
    if commands is not None:
        reply["commands"] = _floats(commands)
    return reply


def _floats(values):
    """{joint name: value} as plain floats for the JSON writer."""
    return {name: float(value) for name, value in values.items()}


def _tool_pose(provider, query):
    arm = parse_qs(query).get("arm", [""])[0]  # a blank value counts as missing
    if not arm:  # the provider is not asked to guess an arm
        raise ValueError("the arm query parameter is required")
    pose = provider.tool_pose(arm)
    # plain floats, so a provider may hand back tuples or array scalars
    return {"arm": arm, "frame": "base",
            "position": [float(v) for v in pose["position"]],
            "quaternion": [float(v) for v in pose["quaternion"]]}


def post_reply(provider, path, headers, rfile):
    """Answer POST /move_joints or /move_cartesian; only a valid command reaches the provider."""
    method, arguments = COMMANDS[path]  # provider method and body checker of this route

    def answer():
        raw = _read_body(headers, rfile)  # always read first: an unread body breaks the reply
        if headers.get_content_type() != JSON_TYPE:
            raise Refused(415, f"a command needs Content-Type: {JSON_TYPE}")
        # the checks run first: a refused body never reaches the provider
        return getattr(provider, method)(*arguments(_parse(raw)))

    return _guarded(answer)  # the provider reply goes out as it is


def _read_body(headers, rfile):
    """The request body, bounded in size."""
    length = int(headers.get("Content-Length") or 0)  # not a number: ValueError, so 400
    if length < 0:  # read(-1) would wait for the client to hang up
        raise ValueError("Content-Length must not be negative")
    if length > MAX_BODY_BYTES:
        rfile.read(min(length, MAX_DRAIN_BYTES))  # drain, or the client may see a reset
        raise Refused(413, f"a command body is at most {MAX_BODY_BYTES} bytes")
    return rfile.read(length)  # no length header: empty


def _parse(raw):
    """The body as a JSON object."""
    # one message for every way the text can fail to parse
    try:
        body = json.loads(raw)
    except (ValueError, RecursionError):  # not JSON, or nested too deep to parse
        raise ValueError("the body is not valid JSON") from None
    if not isinstance(body, dict):  # a list or a bare value names no fields
        raise ValueError("the body must be a JSON object")
    return body


def _check_fields(body, required):
    """Refuse missing and unknown fields: a misspelt speed_scale must not move at full speed."""
    # compare the names sent with the names this command knows
    missing = [name for name in required if name not in body]
    unknown = sorted(set(body) - set(required) - {"speed_scale"})
    if missing:
        raise ValueError(f"missing field(s): {', '.join(missing)}")
    if unknown:  # speed_scale is the one optional field
        raise ValueError(f"unknown field(s): {', '.join(unknown)}")


def _number(value, name):
    """A finite float from a JSON number (not a bool, a string or null)."""
    # bool is an int in Python, so it is named first
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError(f"{name} must be a number")
    # JSON integers have no size limit, floats do
    try:
        result = float(value)
    except OverflowError:  # an integer too large for a float
        raise ValueError(f"{name} must be finite") from None
    if not math.isfinite(result):  # Python's JSON reader accepts NaN and Infinity
        raise ValueError(f"{name} must be finite")
    return result  # safe to hand to the robot


def _numbers(value, name, count):
    """A list of exactly `count` finite floats."""
    if not isinstance(value, list) or len(value) != count:  # a string is not a vector
        raise ValueError(f"{name} must be a list of {count} numbers")
    return [_number(item, name) for item in value]  # each element checked alike


def _speed_scale(body):
    """The speed scale in (0, 1]; 1.0 when the command does not name one."""
    speed = _number(body.get("speed_scale", 1.0), "speed_scale")
    if not 0.0 < speed <= 1.0:  # 1 is the maximum; 0 would never arrive
        raise ValueError("speed_scale must be above 0 and at most 1")
    return speed


def _joint_arguments(body):
    """(targets, speed_scale) of a /move_joints body."""
    _check_fields(body, ["targets"])
    targets = body["targets"]  # the provider judges joint names and limits
    if not isinstance(targets, dict):
        raise ValueError("targets must be an object of {joint: number}")
    # every target must be a finite number
    checked = {name: _number(value, f"targets[{name!r}]") for name, value in targets.items()}
    return checked, _speed_scale(body)


def _cartesian_arguments(body):
    """(arm, position, quaternion, speed_scale) of a /move_cartesian body."""
    _check_fields(body, ["arm", "position", "quaternion"])
    # the provider judges whether the arm exists and the pose is reachable
    if not isinstance(body["arm"], str):
        raise ValueError("arm must be a string")
    position = _numbers(body["position"], "position", 3)
    quaternion = _numbers(body["quaternion"], "quaternion", 4)  # (x, y, z, w)
    return body["arm"], position, quaternion, _speed_scale(body)


# route -> (provider method, the function that checks the body and builds its arguments)
COMMANDS = {"/move_joints": ("move_joints", _joint_arguments),
            "/move_cartesian": ("move_cartesian", _cartesian_arguments)}
