# Arm kinematics

Code: `robot_body/kinematics/`. Tool pose, inverse kinematics and straight-line paths over a MuJoCo model, for sim
motion services. `mujoco` and `numpy` load on first use; importing the package costs nothing. Units: rad, m (m for a
slide joint), quaternion (x, y, z, w). Poses are in the model's WORLD frame (for a fixed robot: its base).

```python
chain = Chain(model, "wrist_body", ["j1", ..., "j7"], tool_pos=(0, 0, -0.1), tool_quat=(1, 0, 0, 0))
pos, quat = chain.forward(joint_state)                  # {joint: value}; may hold every joint of the robot
solution = chain.solve(joint_state, pos, quat)          # {chain joint: value}
path = linear_path(chain, joint_state, pos, quat)       # [{chain joint: value}, ...]
```

The robot (body name, joint names, tool offset) is the caller's data; nothing of one robot is in this package.

| Call | Behaviour |
|---|---|
| `Chain(model, body, joints, tool_pos, tool_quat)` | `model` is an `MjModel`, only read. Joints must be hinge or slide joints that move `body`, else `ValueError` |
| `forward(q)` | tool `(position, quaternion)`. Joints not in `q` take the model's reference value; an unknown name or a non-finite value is a `ValueError` |
| `solve(q_start, pos, quat, restarts=60)` | damped least squares inside the model joint limits, from `q_start`; within 0.1 mm and 0.001 rad. If stuck it retries from fixed pseudo-random starts, so the answer MAY be far from `q_start` (`restarts=0` forbids that). Not complete: an `IKError` means "not found" |
| `within_limits(q)` | `q` with the chain joints clipped into the limits (a measured value can sit a hair outside) |
| `linear_path(chain, q_start, pos, quat, step_m=0.005, step_rad=0.05, max_joint_step=0.2)` | tool on a straight line, orientation by slerp; start not included, last waypoint = target, at least one |

## Errors
- `ValueError`: bad input (shape, nan, zero quaternion, unknown joint, step not above 0). A door answers 400.
- `IKError` (a `RuntimeError`, deliberately not a `ValueError`): no solution inside the limits, or for a path an
  unreachable waypoint or a joint moving more than `max_joint_step` between neighbours. `position_error` /
  `angle_error` hold what was left at the best try (`None` for a jump). A move should answer `success: false`.

## Not done here
- No collision check (self, table, objects): a solution or a path may pass through things.
- No velocity or time profile: the caller times the waypoints.
- Joint limits are the MODEL's; a RobotProfile with tighter limits still clips in the backend, which would move
  the tool off the answer. Keep the two equal.
- A fixed base is assumed; free and ball joints cannot be given in `q`.

## Safety of the caller's state
A `Chain` owns a private `MjData`, never writes the caller's data or model, and holds a lock, so several threads
may share one.

## Tests
`tests/kinematics/` on `tests/fixtures/mjcf/arm7.xml` (a generic lift + 7 joint arm). Engine tests are skipped where
`mujoco` is absent: run `make --no-print-directory test PY=<python with mujoco and pytest>` to include them.
