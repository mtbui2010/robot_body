# Sim-service core

`robot_body/service/`: what every sim service shares, with no ROS and no engine imported.

| Part | Does |
|---|---|
| `contract.py` | topics and rate READ FROM THE PROFILE (`joint_states_topic`, `command_topic`, `state_hz`; a missing one is `ServiceError`, never a default); `ordered()`; `servo_targets(profile, names, positions)` = known joints, finite values, clipped by `clip_to_limits` (the one clip the backends use) |
| `ros_port.py` | `RosPort` ABC: `publish_joint_state(names, positions, stamp)`, `poll_servo()`, `close()`. The ROS 2 class lives outside (rclpy imported lazily there) |
| `core.py` | `ServiceCore(backend, ros_port, profile).tick(dt)`: newest command -> clip -> `set_joint_targets` -> `step(dt)` -> publish in profile order with the sim stamp (`publish=False` skips the publish) |
| `loop.py` | `run_loop(core, profile, dt, steps, should_stop, on_first_state, realtime)`: one `tick(dt, publish=due)` per physics step; the state goes out at the profile `state_hz` of wall time (fixed grid, no drift); `realtime` sleeps so sim time follows the wall clock |
| `motion.py` | `MotionManager(profile)`: timed smoothstep joint goals. Duration = distance / (profile `max_velocity` x scale), scale in (0, 1]: a scale above 1 is refused, the profile speed is a cap; a joint without that fact is refused, never guessed. Targets are clipped by the profile. A new goal on a joint preempts the old one, a servo command on it aborts the goal, `cancel` holds in place. A goal is `succeeded` when the joint is within the tolerance (0.02 rad or m) after the curve, else `aborted` after `settle_s` (3 s sim time). Thread-safe: doors call `submit`/`cancel`, the core calls `update` every tick |
| `actions.py` | `ActionSpec(name, joints, default_scale, tolerance)`, `ActionRunner(manager, specs)`: `start(name, values, scale)`, `result(goal)`, `refuse(name, why)`. The ROS-free half of an action server: the door (robot repo) maps message <-> values and waits on `goal.done` |

Not here yet (round 2): the HTTP door (the robot repos' scene server answers recorded replies, parity test in R2), the real
`RosPort` (rclpy, in the sim container of each robot repo). The Isaac backend is in docs/isaac.md.
kcare_sim's own `sim_service/contract.py` and `RosPort` become thin users of this module when R2 merges the Isaac branch.
