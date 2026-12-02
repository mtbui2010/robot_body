# HttpDoor: scene and camera HTTP routes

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
