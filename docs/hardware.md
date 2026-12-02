# Hardware backend (the real robot)

`robot_body/backend/hardware.py` holds `HardwareBackend`: the real robot behind a safety layer.
It never connects to anything itself. It talks to the robot only through an injected `Transport`
(`backend/transport.py`). This repo ships `FakeTransport` only; the real transport lives in the robot
repo (`kcare_robot`, `aiworker_robot`) or a later round. No test or run in this repo touches a robot,
ROS, a network or a serial port; a lint test (`tests/hardware/test_no_link.py`) forbids those imports.

## Who owns what
| Part | Owner |
|---|---|
| Safety rules (`safety.py`), `HardwareBackend`, `Transport` interface, `FakeTransport` | robot_body |
| The real `Transport` (ROS topics, serial, etc.) and the RobotProfile of the real robot | the robot repo |
| Deciding to move the robot, skills | robot_agent (brain); it commands, the body clips |

## Rules (each has a test in `tests/hardware/test_safety.py`)
- Starts DISARMED; every command is refused (`Refused("disarmed...")`, nothing sent) until `arm()`.
- Every target is clipped to the profile position limits, then to a per-command step:
  `min(max_step, max_velocity * dt)`, `dt` = time since arming or the last send (so a first command right after
  arming cannot move). A missing limit is refused, never guessed.
- An `assumed` limit is refused unless the profile sets `allow_assumed_limits: true`.
- Watchdog: no command or fresh state within `watchdog_s` while armed: the last read positions are sent as a hold,
  the backend disarms and the call is refused.
- `estop()` disarms at once and is latched; re-arming needs `clear_estop()` and then `arm()`.
- `estop()`, `disarm()` and `close()` (while armed) also SEND a hold: the last read positions go to the transport, so
  the robot is told to stop where it is. If no position was ever read there is nothing to hold and nothing is sent: the
  real transport must then stop the robot on its own (see "Real transport must").
- The step limit is measured from the position the robot REALLY holds: `arm()` reads the state first, and a watchdog hold,
  estop, disarm or close reset the reference to the last read state. A target that was commanded but never reached
  cannot let the first command after re-arming move further than `max_velocity * dt`.
- A reading that is not a finite number is dropped (and logged), never trusted and never fed to the watchdog.
- The profile is re-validated when the backend is built (`BackendError`): finite limits with lower < upper, positive
  velocity/step limits, `watchdog_s` finite and > 0. A limit whose source is not exactly `sourced` counts as assumed.
  `allow_assumed_limits` counts only when it is the real bool `True`.
- The position limit has the last word: the result is clamped to [lower, upper] after the step clip; a joint whose
  state is outside the limits by more than one step is refused (the owner decides how to bring it back).
- `joint_state()` returns every profile joint in profile order or raises `NotLoaded` naming the joints without a valid reading.
- A command is validated as a whole: any refusal sends nothing. Refusals are logged with the reason
  (`robot_body.backend`).

## Real transport must
1. Implement `open/close/send/read_state/now` with a monotonic clock and a state stamp from the robot.
2. Bind any server on 127.0.0.1 by default and never send an unclipped value (always go through the backend).
3. Cut power or hold on its own when the link drops (the backend watchdog is the second line, not the first).

Loosening a limit, effort or gain needs the owner's confirmation; tightening is free.
