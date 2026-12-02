# IsaacBackend

`robot_body/backend/isaac.py`: Isaac Lab as a `SimBackend`. The robot comes from the `RobotProfile`; the URDF is the world.
Generalised from kcare_sim's `sim_service/isaac_backend.py`, `issac_pose.py` and `issac_gains.py` (read, not imported).

## Parts
| File | Does | Engine? |
|---|---|---|
| `isaac.py` | `IsaacBackend(urdf, out_dir, headless=True, runtime=None)`: the `SimBackend` logic | no |
| `isaac_pose.py` | `urdf_limits`, `home_pose` (profile home clamped into the URDF limits), `limit_mismatches`, `joint_drift` | no |
| `isaac_gains.py` | `gains_from_profile` (PD table from the joints), `actuator_groups` | no |
| `isaac_runtime.py` | `IsaacLabRuntime`: the only code that imports `isaaclab` (inside methods) | yes, UNPROVEN here |

Tests replace the runtime by `tests/isaac/fake_runtime.py` (same methods), so the adapter logic runs everywhere.

## Behaviour (all from docs/backend.md)
- `capabilities = {physics}`; `camera_frame` raises `Unsupported` (no camera yet).
- `load_world(profile, world=None)`: start the app (once, before any other Isaac use), read the URDF limits, build the world with the
  home pose and the gains of the profile, then check that every profile joint exists in the articulation (else `Refused`, all names listed).
  `world` may name another URDF. A second `load_world` only resets (Isaac cannot rebuild a stage).
- `joint_state()`: the profile joints in profile order; extra articulation joints stay inside the adapter.
- `set_joint_targets()`: all or nothing, clipped by the PROFILE limits. The URDF limits are compared (`parity_notes`), never used to clip.
- `step(dt)`: whole physics steps only. Returns the seconds really advanced; a dt smaller than a step is carried to the next call.
  `sim_time()` is the sum of the returns. `reset()` goes home, time 0, carried time dropped.
- Home: Isaac refuses a default pose outside a joint limit, so a profile home outside the URDF limits is clamped and said in `notes`.
- Gains: `joint.gain` = stiffness; `damping` and `effort_limit` are used when a joint has those facts. No gain = no row and a note
  (the actuator keeps the USD value; nothing is guessed). `RobotProfile` has no `damping` or `effort_limit` field yet: the profile
  stream decides (to unify later); until then only the stiffness reaches Isaac from the profile.

## Running it (the robot repo does this, not this repo)
`backend = IsaacBackend(urdf, out_dir)`; `backend.load_world(profile)`; then `run_loop(ServiceCore(backend, ros_port, profile), profile)`
from the thread that owns the Isaac app (`robot_body.service.loop`, docs/service.md). The `RosPort` is the robot repo's (bundled rclpy).
`backend.is_running()` is false once the app closes.

## Not proven
No Isaac run happened in this repo. `isaac_runtime.py` follows the code of the first robot repo that did run (URDF to USD, implicit PD
actuators, `sim.reset()`, target hold). `reset()` through `sim.reset()` + `robot.reset()` is new and unproven. The kcare adoption step is
the first real run; the conformance case `isaac_real` is skipped (no Isaac here, and the suite profile has no URDF).

## Cameras (stage 2b)
`IsaacBackend(urdf, out_dir, cameras={name: CameraMount(link, pos, quat_xyzw, size_wh, focal_px)})`: the robot repo owns the mount
values (pose in the ROS optical frame on an articulation link, pixel size, fx/fy); the profile only names the camera and its topic.
With a mount the backend declares `camera` (the one shared name, `KNOWN_CAPABILITIES`; the owner's "camera_rgb" is this capability
with rgb8 frames) and `camera_frame(name)` returns H*W*3 rgb8 bytes; without mounts nothing changes. The app is started with
`enable_cameras=True` only when mounts exist. `isaac_runtime_camera.py` spawns Isaac Lab 3.0 `Camera` sensors (older: `TiledCamera`; the
`rot` order differs: 3.0 is xyzw) before `sim.reset()` and reads `camera.data.output["rgb"]`. The service core publishes frames through
`CameraFeed` + `RosPort.publish_image` at `camera_hz` (default 5) of sim time. Principal point offsets are not modelled (centred).
