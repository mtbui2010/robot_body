# Backends

Code: `robot_body/backend/{errors,base,fake}.py`. Units SI (rad, m, s). A profile is any object shaped like
`RobotProfile` (`joints[i].name/.lower.value/.upper.value/.home.value`, `cameras[i].name/.size_wh.value`).

## Classes
| Class | Adds |
|---|---|
| `Backend` | `capabilities`, `require(cap)`, `joint_state()`, `set_joint_targets()`, `camera_frame(name)`, `close()` |
| `SimBackend(Backend)` | `load_world(profile, world)`, `step(dt)`, `sim_time()`, `reset()` |
| `HardwareBackend(Backend)` | `connect()`, `arm()`, `disarm()`, `estop()`, `is_armed` (abstract; the safety layer is in `hardware.py`) |
| `FakeBackend(with_camera=False)` | ideal joints, records `calls`; `FakeBackend.minimal()` has no camera |

Errors: `BackendError` > `Unsupported` (missing capability), `NotLoaded`, `Refused(reason)`.
Capabilities (`KNOWN_CAPABILITIES`): `camera`, `physics`, `skills`, `symbolic_state`, `realtime_clock`.

## Units, frames, what the state carries
SI everywhere: rad, m, s; quaternions (when a pose appears) are xyzw. `joint_state()` carries POSITIONS only, in profile
order. Velocity, effort, a base or world pose and a stamp are not in this interface yet (the stamp of a published state
is `sim_time()` for a sim and the transport clock for the real robot). A wheeled-base pose (MuJoCo base_forward) has no
place yet: it is listed in docs/profile.md under "to unify later" and needs the owner's decision before a field is added.

## Frames
`camera_frame(name)` returns bytes with `.width`, `.height`, `.encoding`. The fake gives `gray8` (1 byte per pixel). A
real camera backend must say `rgb8` (H*W*3, the layout of robot_agent's CameraFrame, contract/bus.py:59-64) so a brain can
use it. A camera whose `size_wh` is unknown (null in the profile) raises `Unsupported`; the size is never guessed.

## Fixed-step engines
`step(dt)` returns the seconds REALLY advanced. An engine with one physics step (Isaac) advances whole steps and may
advance less or nothing; `sim_time()` grows by exactly the return value and callers use the return value.
`FakeBackend(fixed_dt=...)` models this and has its own tests.

## Profile needs
`profile.capabilities` (names from `robot_body/capabilities.py`) are what the robot needs from a backend. `load_world`
raises `Unsupported` when the backend does not declare one of them. The robot_agent pack manifest `capabilities` is a
different thing (a dict of hardware features such as `arms: 1`); it stays in the pack and is not copied here.

## Adapting the Isaac service backend (round 2)
The in-flight Isaac `SimBackend` (kcare_sim branch issac-service, `sim_service/backend.py`) has a different shape: its
`load_world()` takes no arguments, it owns `limits()` and reads limits from the URDF, it has no `sim_time()`, `reset()` or
capabilities, its `joint_state()` returns every articulation joint, and its `step(dt)` ignores dt. R2 resolves it like this:
- `robot_body` is the one interface. The Isaac class becomes `robot_body/backend/isaac.py` and is adapted to it:
  `load_world(profile, world)` (the URDF is the world), `sim_time()`, `reset()`, `capabilities`.
- Limits have ONE source: the profile. `limits()` is not part of the interface; the Isaac URDF limits are checked
  against the profile by a parity test, never used to clip.
- `joint_state()` is filtered to the profile joints in profile order; extra articulation joints stay inside the adapter.
- `step(dt)` returns the real advance (see Fixed-step engines).
- The two `RosPort` ABCs become the one in `robot_body/service/ros_port.py`; `contract.ordered/servo_targets` of kcare_sim
  become `robot_body.service.contract` (topics and rate read from the profile).

## Rules every backend follows
- `joint_state()` returns every profile joint, in profile order, as floats.
- Unknown joint name or a non-finite value: `Refused`, and nothing of that call is applied.
- Targets are clipped to the profile limits (the body is the last line of defence).
- `load_world` puts joints at `home` and time at 0; calling it again resets.
- `camera_frame` raises `Unsupported` without the `camera` capability.
- `close()` twice is fine; any other use after close raises `BackendError`; use before load raises `NotLoaded`.
- Same calls give the same output. Engines are imported lazily inside their own module.

## Conformance suite
`tests/conformance/` runs one set of tests for every backend. Add a backend by dropping
`tests/conformance/factories_<name>.py` that exports `CASES = [Case("name", make, world, with_camera)]`
(`Case` is in `conftest.py`). Capability tests skip only through `needs(backend, cap)`.
A backend with `skills` must also offer `call_skill(name, **args)` (result with `.ok`, `.duration_s`) and
`example_skill`; with `symbolic_state`, `symbolic_state() -> dict`.
Hardware is not in this list: it has `tests/hardware/` and a fake transport. `tests/integration/` runs the fake and
hardware backends on profiles built by `load_profile` from the fixtures (not on stand-ins).

`HardwareBackend` here is the abstract base; the concrete safety class in `hardware.py` subclasses it.
