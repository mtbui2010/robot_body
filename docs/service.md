# Sim-service core

`robot_body/service/`: what every sim service shares, with no ROS and no engine imported.

| Part | Does |
|---|---|
| `contract.py` | topics and rate READ FROM THE PROFILE (`joint_states_topic`, `command_topic`, `state_hz`; a missing one is `ServiceError`, never a default); `ordered()`; `servo_targets(profile, names, positions)` = known joints, finite values, clipped by `clip_to_limits` (the one clip the backends use) |
| `ros_port.py` | `RosPort` ABC: `publish_joint_state(names, positions, stamp)`, `poll_servo()`, `close()`. The ROS 2 class lives outside (rclpy imported lazily there) |
| `core.py` | `ServiceCore(backend, ros_port, profile).tick(dt)`: newest command -> clip -> `set_joint_targets` -> `step(dt)` -> publish in profile order with the sim stamp |

Not here yet (round 2): the HTTP door (the robot repos' scene server answers recorded replies, parity test in R2), the real
`RosPort` (rclpy, in the sim container of each robot repo), the timer that calls `tick` at `state_hz`.
kcare_sim's own `sim_service/contract.py` and `RosPort` become thin users of this module when R2 merges the Isaac branch.
