# MuJoCoBackend

Code: `robot_body/backend/mujoco.py`. A `SimBackend` over one MuJoCo model. Import costs nothing: the engine
(`import mujoco`) is loaded inside the methods that need it, so the package imports without it.

## What it does
| Call | Behaviour |
|---|---|
| `MuJoCoBackend(with_camera=False)` | declares `physics`; `camera` only when asked (frames need an OpenGL context) |
| `load_world(profile, world)` | loads the MJCF, maps every profile joint to its qpos and to the position actuator that drives it, resets to the profile home |
| `set_joint_targets(t)` | validates (all or nothing), clips to the PROFILE limits, writes the actuator `ctrl`; a joint with no position actuator is refused |
| `step(dt)` | whole physics steps: `round(dt / timestep)`; returns the seconds really advanced, `sim_time()` grows by exactly that |
| `joint_state()` | qpos of every profile joint, profile order |
| `reset()` | engine data cleared, profile home as qpos AND as actuator target (the pose is held), time 0 |
| `camera_frame(name)` | `RgbFrame` (`encoding="rgb8"`, H*W*3 bytes) rendered at the profile `size_wh`; `Unsupported` without the capability or with an unknown size; `Refused` for an unknown camera |

## World argument
A path to an MJCF file, or `{"mjcf": path, "cameras": {profile camera name: MJCF camera name}}`. With no world the
profile's `assets["mjcf"]` is used when the profile has one (the profile schema has no `assets` field yet, so today the
robot repo passes the path). The camera map is needed when the robot names a camera differently from its MJCF.

## Rules kept
Targets are clipped to the profile limits first (the MJCF `ctrlrange` clamps again inside the engine). A profile joint
missing from the MJCF is refused with its name. Joint positions are in the profile units (rad, m); the MJCF must use
radians (`<compiler angle="radian"/>`, the MuJoCo default is degrees, a trap for hinge ranges).

## Tests
- `tests/conformance/factories_mujoco.py` adds cases `mujoco` and `mujoco_camera` to the shared suite; with no
  `mujoco` package the list is empty and nothing is collected.
- `tests/mujoco/test_mujoco_backend.py`: physics (not teleported), clipping, camera, errors; skipped as a whole without
  the engine (`importorskip`). One test loads the real robot MJCF from `/kcare_parent/...` and runs only where it is mounted.
- `tests/fixtures/mjcf/demo.xml`: a tiny world (3 joints, 1 camera, no gravity, light stiff joints so a target is reached
  within the 0.1 s the shared suite waits). Tuned for the fixture only; it never changes a limit of a real robot.

## Run the real engine (read-only, in a sim container that has `mujoco` and `pytest`)
`docker exec -w /kcare_parent/robot_body_wt_<name> -e MUJOCO_GL=egl <sim container> python3 -m pytest -p no:cacheprovider
tests/mujoco tests/conformance -k mujoco`. The worktree is mounted read-only, so `-p no:cacheprovider` is needed.
Never stop or restart the container; the test uses no port and no ROS.
