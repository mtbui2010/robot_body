# HttpDoor: scene, camera and motion HTTP routes

`robot_body/door/http_door.py`. A door next to the ROS door (docs/service.md): it answers the dashboard and a brain's
http camera connection from any backend. Stdlib only; PIL loads at the first image encode.

| Request | Reply |
|---|---|
| `GET /health` | `{"ok": true, "scene", "sim_time"}` (3 decimals) |
| `GET /scene` | `{"scene", "robot", "cameras", "items": {name: {"mass_kg", "pos"}}, "ros_bridge": false}` |
| `GET /snapshot.png?camera=N` | PNG, default camera `overview`; unknown camera 404 |
| `POST /camera/<name>` | `{"rgb": base64 JPEG, "width", "height"}`; unknown camera 404 |
| other | 404 `{"error": "not found"}`; backend without the `camera` capability: 501 |

```python
door = HttpDoor(backend, scene, lock=physics_lock, host="127.0.0.1", port=9011)
door.serve_forever()          # or door.start() for a background thread; door.close() to stop
```

- `backend` needs `camera_frame(name)` (frame with `.width`, `.height`, encoding `rgb8` or `gray8`) and `sim_time()`.
- `scene` is world content, not robot state: `name`, `robot`, `camera_names()`, `items()` (raw numbers; the door rounds).
- One `lock` is shared with the thread that steps the backend, so a render never overlaps a step.
- Binds `127.0.0.1` unless the robot repo passes another host (a container sets `0.0.0.0`).
- Parity: the robot repo keeps a recording of its old server's replies and replays it against the door.

## Motion routes (optional)

`HttpDoor(..., motion=provider)` adds the routes below (`door/motion_routes.py`). With `motion=None`, the default,
these paths are 404 like any unknown path. Units: rad, m, quaternion `(x, y, z, w)`.

| Request | Reply |
|---|---|
| `GET /joint_states` | `{"joints": {name: position}}`, plus `"commands"` when the provider has them (below) |
| `GET /tool_pose?arm=N` | `{"arm", "frame": "base", "position", "quaternion"}`; no arm: 400 |
| `POST /move_joints` `{"targets": {joint: value}, "speed_scale"}` | 200 with `R` |
| `POST /move_cartesian` `{"arm", "position", "quaternion", "speed_scale"}` | 200 with `R` |

`R` = `{"success", "status", "message", "final": {joint: value}}`. A move that fails (an unreachable pose) is still
200, with `success` false: check `success`, not the status code.

The provider the robot repo writes has `joint_state()`, `tool_pose(arm)` -> `{"position", "quaternion"}`,
`move_joints(targets, speed_scale)` and `move_cartesian(arm, position, quaternion, speed_scale)`. It raises
`ValueError` for bad input (unknown arm or joint). It must be thread-safe: the door calls it **without** the door
lock, from several threads at once, because a move blocks while the physics steps under that lock. Joint limits,
reachability and what a second move does while one runs are the provider's job; the door has no stop route.

Optional: `joint_commands()` -> `{joint: commanded target}` of the joints no move is using (`None` or no method: the
`commands` key is left out). A joint resting away from its command stopped short of it, for example a gripper that
closed onto an object.

Refusals (the provider is not called):

| Case | Status |
|---|---|
| command without `Content-Type: application/json` | 415 |
| not a JSON object; missing or unknown field; wrong type or length; `NaN`/`Infinity`; `speed_scale` outside (0, 1] | 400 |
| body over 64 KiB | 413 |
| provider raises `ValueError` / any other error (called, then failed) | 400 / 500 |

- `speed_scale` is optional (1.0). Unknown fields are refused so a misspelt one cannot move at full speed.
- A door with `motion` on a non-loopback host (`0.0.0.0`, `""`, a LAN address) raises `ValueError` at
  construction. `allow_remote_motion=True` opts in: there is no authentication, so use it only where the network is
  closed (for example a container whose port is published on the host's `127.0.0.1`).
- The content type rule stops a web page's simple cross-origin POST (the door answers no preflight). The door does
  not check the `Host` header, so it does not stop DNS rebinding.
