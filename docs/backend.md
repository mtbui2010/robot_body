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
Hardware is not in this list: it has `tests/hardware/` and a fake transport.

`HardwareBackend` here is the abstract base; the concrete safety class in `hardware.py` subclasses it.
