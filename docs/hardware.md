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
- A command is validated as a whole: any refusal sends nothing. Refusals are logged with the reason
  (`robot_body.backend`).

## Real transport must
1. Implement `open/close/send/read_state/now` with a monotonic clock and a state stamp from the robot.
2. Bind any server on 127.0.0.1 by default and never send an unclipped value (always go through the backend).
3. Cut power or hold on its own when the link drops (the backend watchdog is the second line, not the first).

Loosening a limit, effort or gain needs the owner's confirmation; tightening is free.
