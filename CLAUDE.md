# robot_body

Shared robot BODY: RobotProfile (data), backends (sim: MuJoCo, Isaac, symbolic, Fake; real: HardwareBackend),
sim-service core, ports registry and run conventions. Package `robot_body`; stdlib + pyyaml only.

- Tests: `make test` = pytest (set `PY=` to a python with pytest); `make ci` = test; green before a change is done.
- Code: `robot_body/` (profile, backend, ports, service); tests: `tests/`; docs: `docs/`; make fragments: `mk/`.
- Do not edit an existing test to make it pass; ask first.
- Work on a branch in a worktree (`wt_new robot_body TASK`); never commit on main.

## Roles
- Brain = `robot_agent`; body = this repo. Robot repos (`kcare_robot`, `aiworker_robot`) hold the skills, the
  config and the real RobotProfile of the real robot AND the sim, and own the containers.

## Permissions
| Rule | Meaning |
|---|---|
| Brain commands body | the body knows nothing about the brain: no `robot_agent` import |
| Body is the last line of defence | it clips every target to the profile limits; no limit => refuse |
| Loosening needs the OWNER | raising a limit, effort or gain needs the owner's confirmation; tightening is free |
| Robot repos always ask before merge | `robot_agent`, `kcare_robot`, `aiworker_robot`: owner says "merge X" |
| Services listen on 127.0.0.1 | any robot-commanding service binds localhost by default |
| Containers belong to robot repos | no Dockerfile or compose here; mk fragments read `SIM_CONTAINER` |

## Code rules (lint-tested in tests/test_lint.py)
- No robot names (`kcare`, `aiworker`, `ffw`, `xarm`, `robotis`) in `robot_body/`; profiles are data in tests/fixtures or docs.
- No engine or ROS import at import time (mujoco, isaac, rclpy, ...): backends import their engine lazily.
- Never import `robot_agent`. No Dockerfile or compose file in the repo.
- Short English comment per meaningful line; functions <= 80 lines; files <= 600.
- Never fabricate numbers: every profile value is `sourced` (with ref) or `assumed` (with note).
- Never `git stash`, never `--force`; never connect to a real robot from tests.
