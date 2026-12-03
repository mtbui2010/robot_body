# Reference

Lookup tables. Rows about `kill`, the verdict, kinematics and motion routes are **not yet on GitHub**. Every row comes from `docs/*.md`, `mk/` or the code; the file is named.

## Commands {#commands}

Run from the repo root with `python3` (needs `pyyaml`).

| Command | Does | Source |
|---|---|---|
| `python -m robot_body.profile check FILE [--json]` | load and check a profile; exit 0 ok, 1 broken; `--json` prints sorted json (same bytes every run) | `robot_body/profile/__main__.py:12-40` |
| `python -m robot_body.ports show --slot S --distro D [--mode M] [--field F] [--json]` | the numbers of a slot; `--mode` defaults to mujoco and only moves `api`; `--profile FILE` reads the slot from a profile | `robot_body/ports/__main__.py:21`, `docs/ports.md` |
| `python -m robot_body.ports check [--assign NAME=SLOT]... [--robot-file F]...` | exit 1 on a clash (two robots on one slot, bad slot, reused value) | `robot_body/ports/__main__.py:42` |
| `python -m robot_body.ports.owner terminate --port P --marker M [--token-file F] [--dry-run]` | stop the listener on P only if it carries the marker (and the token) | `robot_body/ports/owner.py:158-176` |
| `python -m robot_body.ports.owner kill --port P [--grace S] [--dry-run]` | stop **any** listener on P, no ownership check | `owner.py:300` |
| `python -m robot_body.ports.owner kill --port P --ask [--yes]` | the [run guard](ports-and-run.md#guard) | `owner.py:276` |
| `python -m robot_body.ports.owner newtoken --file F` | write a fresh random launch token (owner-only file) | `robot_body/ports/owner.py:46` |
| `make test` / `make ci` | pytest (`PY=` picks a python with pytest); `ci` = test | `CLAUDE.md:6` |

`--field` is one of `real`, `api`, `proof`, `scene`, `ros_domain`, `proof_domain` (`docs/ports.md`, "Commands").

## Make targets of a robot repo {#targets}

From `mk/robot.mk`, `mk/sim_ctl.mk` and `mk/run_verdict.mk`:

| Target | Meaning |
|---|---|
| `run`, `status`, `logs` | real robot with no `SIM`; the sim of `SIM=<mode>` otherwise |
| `sim`, `sim-status`, `sim-logs` | the same three with `SIM=$(SIM_DEFAULT)` unless `SIM` is given (`robot.mk:38-42,89-91`) |
| `terminate <port>...`, `sim-terminate` | stop whatever listens on the ports; `PORT=<n>` also works (`robot.mk:75-88`) |
| `simctl-run` = terminate, ensure, start | container flow (`sim_ctl.mk:31`) |
| `simctl-status`, `simctl-logs` | `docker ps` and `docker logs` of `SIM_CONTAINER` (`sim_ctl.mk:47-52`) |
| `run` with `mk/run_verdict.mk` | ends with `RUNNING`, `FINISHED` or `FAILED` |

## Variables {#variables}

Set by the robot repo before the include (`docs/makefile.md`, "Variables"):

| Variable | Required | Meaning |
|---|---|---|
| `ROBOT` | yes | name used in the marker `ROBOT_BODY_SIM=<ROBOT>-<distro>` and the token file |
| `SIM_MODES` | yes | valid sims, e.g. `mujoco issac symbolic` |
| `SIM_CONTAINER` | for container modes | container that runs the sim; the repo owns it |
| `SIM_CMD_<mode>` | for container modes | command that serves the mode inside the container |
| `PROFILE_FILE` or `SLOT` | one of them | slot of the robot; default slot 0 |
| `SIM_DEFAULT` | no | mode of `make sim` (default `mujoco`, `robot.mk:15`) |
| `SIM_OWN_MODES` | no | modes with their own `run-<mode>` etc. targets |
| `REAL_RUN`, `REAL_STATUS`, `REAL_LOGS` | no | real-robot commands; unset = refused |
| `RUN_ROBOT` | for the verdict | robot name in the verdict line (`mk/run_verdict.mk`) |
| `ROS_DISTRO` / `ROS_DISTROS` | no | default `humble` / valid `humble jazzy` (`robot.mk:17-18`) |
| `PY`, `DOCKER`, `RUN_PORT`, `ROS_DOMAIN`, `TERMINATE_PREFIX`, `LOG_LINES` | no | see `mk/sim_ctl.mk`; `DOCKER=echo` makes a dry test |
| `ROBOT_BODY_DIR` | no | where the robot repo finds `robot_body`; the include path is `$(ROBOT_BODY_DIR)/mk/robot.mk` |

Environment given to the sim by `start`: `ROBOT_BODY_SIM=<robot>-<distro>`, `ROBOT_BODY_LAUNCH=<token>`, `ROS_DOMAIN_ID=<n>` (`mk/sim_ctl.mk:45`).

## Port formula {#port-table}

| Value | Formula | Slot 0 | Slot 1 |
|---|---|---|---|
| real robot API | 8200 + 10s | 8200 | 8210 |
| sim API | 8201 + 10s + m | 8201 / 8202 / 8203 | 8211 / 8212 / 8213 |
| proof port | 8101 + 10s + d | 8101 / 8102 | 8111 / 8112 |
| scene port | 9001 + 10s + d | 9001 / 9002 | 9011 / 9012 |
| ROS domain | 31 + 20s + d | 31 / 32 | 51 / 52 |
| proof domain | 41 + 20s + d | 41 / 42 | 61 / 62 |

`d`: humble 0, jazzy 1. `m`: mujoco 0, issac 1, symbolic 2 (`isaac` is accepted as `issac`). Source: `robot_body/ports/slots.py:19-34`, `docs/ports.md`.

## Errors and capabilities {#errors}

- Errors: `BackendError` > `Unsupported`, `NotLoaded`, `Refused(reason)` (`robot_body/backend/errors.py`; `docs/backend.md`).
- Capabilities: `camera`, `physics`, `skills`, `symbolic_state`, `realtime_clock` (`robot_body/capabilities.py:5`).

## Also in the package {#more}

| Part | What it does | Doc |
|---|---|---|
| `robot_body/service/` | the sim-service core, timed motions, camera publishing | `docs/service.md` |
| `robot_body/door/` | HTTP routes for scene and cameras; optional motion routes (joint state, tool pose, two moves). Binds `127.0.0.1`; no stop route | `docs/http_door.md` |
| `robot_body/kinematics/` | tool pose, inverse kinematics and straight paths on a MuJoCo model, for sims. No collision check | `docs/kinematics.md` |

## Docs of the repo

`docs/profile.md`, `backend.md`, `hardware.md`, `ports.md`, `makefile.md`, `service.md`, `mujoco.md`, `isaac.md`, `symbolic.md`, `http_door.md`, `kinematics.md`. This site summarises the first five. The Isaac and MuJoCo docs were not read in depth for this site (not checked).

## Open questions found while writing

- The profile fixture `kcare.yaml` still cites `kcare_sim/...` paths; that repo is now the `sim/` part of `kcare_robot` (fixture left as is).
- The toy profile fails `profile check`: it holds only a slot, for the make fragments (see [A robot as data](profile.md#check)).
- No real launcher goes through `HardwareBackend` yet. `kcare_robot` has its own (`mk/real.mk`); `aiworker_robot` refuses `make run` without `SIM`. The refusal text in `mk/robot.mk:35` still says a transport is needed.
