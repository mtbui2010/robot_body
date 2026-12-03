"""HttpDoor: the scene, camera and (optional) motion HTTP routes of a sim, served from any backend.

Routes (replies are JSON unless noted; every error is {"error": "..."}):
  GET  /health                -> {"ok": true, "scene", "sim_time"}
  GET  /scene                 -> scene name, robot, camera names, items (mass, position), ros_bridge
  GET  /snapshot.png?camera=N -> PNG of camera N (default "overview"); unknown camera -> 404
  POST /camera/<name>         -> {"rgb": base64 JPEG, "width", "height"}; unknown camera -> 404
  anything else               -> 404 {"error": "not found"}; a backend without a camera -> 501

With `motion=` the door also serves joint state, tool pose and move commands (motion_routes.py).

The door needs two things from the backend (`camera_frame(name)`, `sim_time()`) and four from the
scene (`name`, `robot`, `camera_names()`, `items()`). Stdlib only; PIL loads at the first encode.
"""
import base64
import io
import ipaddress
import json
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from ..backend.errors import Unsupported
from . import motion_routes

DEFAULT_CAMERA = "overview"  # the snapshot camera when the query names none
JPEG_QUALITY = 85  # the quality the recorded replies were made with
CAMERA_PREFIX = "/camera/"  # POST routes under this prefix name a camera


def pil_encode(frame, fmt):
    """Encode a raw frame (gray8 or rgb8, with .width and .height) as PNG or JPEG bytes."""
    from PIL import Image  # noqa: PLC0415  (lazy: the door imports without an image library)
    # one byte per pixel is gray, three are RGB
    mode = "L" if getattr(frame, "encoding", "rgb8") == "gray8" else "RGB"
    image = Image.frombytes(mode, (frame.width, frame.height), bytes(frame))
    buffer = io.BytesIO()
    options = {"quality": JPEG_QUALITY} if fmt == "JPEG" else {}  # PNG takes no quality
    # write the image into memory and hand back its bytes
    image.save(buffer, format=fmt, **options)
    return buffer.getvalue()


def send(request, code, body, content_type):
    """Write one complete reply."""
    # status line and the two headers every client needs
    request.send_response(code)
    request.send_header("Content-Type", content_type)
    request.send_header("Content-Length", str(len(body)))
    # send the headers, then the body
    request.end_headers()
    request.wfile.write(body)


def send_json(request, obj, code=200):
    """Write a JSON reply (default separators: the bytes the recorded replies hold)."""
    send(request, code, json.dumps(obj).encode(), "application/json")


class HttpDoor:
    """A small HTTP server over a backend and a scene; one lock keeps reads off the physics."""

    def __init__(self, backend, scene, lock=None, host="127.0.0.1", port=0, encode=pil_encode,
                 motion=None, allow_remote_motion=False):
        self.backend = backend  # camera_frame(name) and sim_time()
        self.scene = scene  # name, robot, camera_names(), items()
        self.lock = lock or threading.Lock()  # share it with the thread that steps the backend
        self.host = host  # localhost unless the robot repo opens it up (a container sets 0.0.0.0)
        self.encode = encode  # (frame, "PNG" | "JPEG") -> bytes; tests inject a stub
        self.motion = motion  # thread-safe motion provider; None: the motion routes do not exist
        self._server = ThreadingHTTPServer((host, port), self._handler_class())
        if motion is not None and not allow_remote_motion:
            self._refuse_remote()
        self.port = self._server.server_address[1]  # the real port when 0 was asked for
        self._thread = None  # set by start()

    def _refuse_remote(self):
        """Close and raise unless the bound address is loopback: these routes command the robot."""
        address = self._server.server_address[0]  # the address really bound ("" means 0.0.0.0)
        if not ipaddress.ip_address(address).is_loopback:
            self._server.server_close()
            raise ValueError(f"motion routes on non-loopback host {address} need "
                             "allow_remote_motion=True")

    def start(self):
        """Serve in a background thread."""
        # a daemon thread so the process can exit while serving
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def serve_forever(self):
        """Serve in the calling thread until the process ends."""
        # blocks until close() is called from another thread
        self._server.serve_forever()

    def close(self):
        """Stop serving and free the port; calling it twice is fine."""
        if self._thread is not None:  # shutdown() blocks unless serve_forever is running
            self._server.shutdown()
            self._thread = None
        self._server.server_close()

    def health(self):
        """The /health body."""
        sim_time = round(float(self.backend.sim_time()), 3)  # the clock, to the millisecond
        # the shape of the recorded reply
        return {"ok": True, "scene": self.scene.name, "sim_time": sim_time}

    def scene_info(self):
        """The /scene body: masses to the gram and positions to the millimetre."""
        # round every item the way the recorded reply does
        items = {name: {"mass_kg": round(item["mass_kg"], 3),
                        "pos": [round(float(v), 3) for v in item["pos"]]}
                 for name, item in self.scene.items().items()}
        return {"scene": self.scene.name, "robot": self.scene.robot,
                "cameras": list(self.scene.camera_names()), "items": items, "ros_bridge": False}

    def _handler_class(self):
        """The request handler class bound to this door."""
        door = self  # the handler class below is built per door

        class Handler(BaseHTTPRequestHandler):
            # route a GET to the door
            def do_GET(self):
                door.handle_get(self)

            # route a POST to the door
            def do_POST(self):
                door.handle_post(self)

            def log_message(self, fmt, *args):  # no stderr line per request
                return None

        return Handler

    def handle_get(self, request):
        """Answer one GET under the shared lock (a render and a physics step never overlap)."""
        # split the path from the query string
        url = urlparse(request.path)
        if self.motion is not None and url.path in motion_routes.GET_ROUTES:
            # without the lock: the provider guards itself
            send_json(request, *motion_routes.get_reply(self.motion, url.path, url.query))
            return
        with self.lock:
            if url.path == "/health":
                send_json(request, self.health())
            # scene content, then the camera snapshot, then the unknown path
            elif url.path == "/scene":
                send_json(request, self.scene_info())
            elif url.path == "/snapshot.png":
                camera = parse_qs(url.query).get("camera", [DEFAULT_CAMERA])[0]
                self._send_image(request, camera)
            else:
                # anything else is not a route
                send_json(request, {"error": "not found"}, 404)

    def handle_post(self, request):
        """Answer one POST: a motion command, or /camera/<name> (its body is read and ignored)."""
        # the path decides the route; the body is drained first
        url = urlparse(request.path)
        if self.motion is not None and url.path in motion_routes.COMMANDS:
            # without the lock: a move blocks while the physics steps under it
            send_json(request, *motion_routes.post_reply(self.motion, url.path,
                                                         request.headers, request.rfile))
            return
        length = int(request.headers.get("Content-Length") or 0)
        if length:
            request.rfile.read(length)  # an unread body would corrupt the next request
        # only camera POSTs exist
        if not url.path.startswith(CAMERA_PREFIX):
            send_json(request, {"error": "not found"}, 404)
            return
        with self.lock:  # same lock as GET: one render at a time
            self._send_camera_json(request, url.path[len(CAMERA_PREFIX):])

    def _frame(self, request, camera):
        """The backend frame for a scene camera, or None after the error reply was sent."""
        # a camera the scene does not list is a 404, whatever the backend knows
        if camera not in self.scene.camera_names():
            send_json(request, {"error": f"unknown camera {camera!r}"}, 404)
            return None
        try:
            # the backend renders; it may lack the camera capability
            return self.backend.camera_frame(camera)
        except Unsupported as err:  # no camera in this backend: the route exists, so not a 404
            send_json(request, {"error": str(err)}, 501)
            return None

    def _send_image(self, request, camera):
        """Reply with the PNG of a camera."""
        # ask the backend for the frame
        frame = self._frame(request, camera)
        if frame is not None:  # the error reply is already sent otherwise
            send(request, 200, self.encode(frame, "PNG"), "image/png")

    def _send_camera_json(self, request, camera):
        """Reply with the JSON a brain's http camera connection reads."""
        # encode the frame as a JPEG inside the JSON
        frame = self._frame(request, camera)
        if frame is not None:  # the error reply is already sent otherwise
            jpeg = base64.b64encode(self.encode(frame, "JPEG")).decode("ascii")
            send_json(request, {"rgb": jpeg, "width": frame.width, "height": frame.height})
