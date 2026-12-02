# SymbolicBackend: symbolic_robot as a SimBackend

`robot_body/backend/symbolic.py`. Read-only study of symbolic_robot (R1); the real adapter is R2.

## What symbolic_robot is
- `Robot.call(skill, **args) -> Result` (symbolic_robot/domains/factory/robot.py:53). `Result` has `ok, msg, code, data, duration_s, truth` (result.py).
- `SimClock.advance(dt)` (clock.py) moves only when a skill reports a duration; nothing waits in real time (robot.py:67).
- The world is `World.snapshot() -> {obj: {cls, at, label, color}}` (domains/factory/world.py:142).
- `LiveBackend` (backend.py) wraps a domain episode: `reset`, `call`, `snapshot`.
- It has NO joints: one abstract arm and gripper.
- The household domain `symbolic_robot/domains/home/` is frozen (tag `home-sim-freeze-r19`, symbolic_robot CLAUDE.md rule 4); robot_body never asks it to change.

## Mapping to SimBackend
| SimBackend | SymbolicBackend |
|---|---|
| `load_world(profile, world)` | `world` is a `SymbolicWorld` or a factory (class or function) returning one; joints go to `home`, world is reset |
| `joint_state()`, `set_joint_targets()` | numeric, profile-shaped; each joint equals its clipped target at once (ideal, no dynamics) |
| `step(dt)` | `sim_time += dt`; pure bookkeeping, the world is untouched |
| `sim_time()` | steps plus the `duration_s` of every skill call |
| `reset()` | `world.reset()`, joints home, time 0 |
| capability `skills` | `call_skill(name, **args)` runs `world.call`; an unknown skill returns `ok=False` (the world decides, no exception) |
| capability `symbolic_state` | `symbolic_state() -> {"world": snapshot}`, JSON-able, not changed by `step` |
| `camera_frame` | `Unsupported` (no `camera`, no `physics`) |

The injected protocol is `SymbolicWorld` (`call`, `snapshot`, `reset`). robot_body does not import symbolic_robot.

## Decision
Joint-like state is NOT symbolic predicates. Joints stay numeric so the same service loop, profile and conformance suite apply to every backend.

## Unknowns (not guessed)
- (a) Should symbolic places (`at`) map to base-pose joints? R1: no base joints.
- (b) symbolic_robot has no robot profile (its `profiles/` are fault profiles). R1 tests use a small stand-in profile; R2 decides the real one.
- (c) Duration ticks `sim_time` only through `call_skill`, not through `step`. symbolic_robot's own clock also advances inside `Robot.call`; the R2 adapter must keep the two equal (read the robot clock, do not add twice).

## R2 adapter (symbolic_robot side, not done here)
A small class that gives `call` (`LiveBackend.call`), `snapshot` (world snapshot plus `observe()` of the robot) and `reset` (`LiveBackend.reset`). Test: `symbolic_robot/tests/test_robot_body_backend.py` runs the conformance cases against it.

## Tests
`tests/symbolic/` (a tiny in-test world) and the shared suite via `tests/conformance/factories_symbolic.py`.
