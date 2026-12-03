# Reference

Lookup tables. Every row comes from `docs/*.md`, `mk/` or the code; the file is named.

## Commands {#commands}

Run from the repo root with `python3` (needs `pyyaml`).

| Command | Does | Source |
|---|---|---|
| `python -m robot_body.profile check FILE [--json]` | load and check a profile; exit 0 ok, 1 broken; `--json` prints sorted json (same bytes every run) | `robot_body/profile/__main__.py:12-40` |
| `python -m robot_body.ports show --slot S --distro D [--mode M] [--field F] [--json]` | the numbers of a slot; `--mode` defaults to mujoco and only moves `api`; `--profile FILE` reads the slot from a profile | `robot_body/ports/__main__.py:21`, `docs/ports.md` |
| `python -m robot_body.ports check [--assign NAME=SLOT]... [--robot-file F]...` | exit 1 on a clash (two robots on one slot, bad slot, reused value) | `robot_body/ports/__main__.py:42` |
| `python -m robot_body.ports.owner terminate --port P --marker M [--token-file F] [--dry-run]` | stop the listener on P only if it carries the marker (and the token) | `robot_body/ports/owner.py:125-158` |
| `python -m robot_body.ports.owner newtoken --file F` | write a fresh random launch token (owner-only file) | `robot_body/ports/owner.py:38` |
| `make test` / `make ci` | pytest (`PY=` picks a python with pytest); `ci` = test | `CLAUDE.md:6` |

`--field` is one of `real`, `api`, `proof`, `scene`, `ros_domain`, `proof_domain` (`docs/ports.md`, "Commands").

## Make targets of a robot repo {#targets}

From `mk/robot.mk` and `mk/sim_ctl.mk`:

| Target | Meaning |
|---|---|
| `run`, `terminate`, `status`, `logs` | real robot with no `SIM`; the sim of `SIM=<mode>` otherwise |
| `sim`, `sim-terminate`, `sim-status`, `sim-logs` | the same four with `SIM=$(SIM_DEFAULT)` unless `SIM` is given (`robot.mk:19,55-58`) |
| `simctl-run` = terminate, ensure, start | container flow (`sim_ctl.mk:31`) |
| `simctl-status`, `simctl-logs` | `docker ps` and `docker logs` of `SIM_CONTAINER` (`sim_ctl.mk:47-52`) |

## Variables {#variables}

Set by the robot repo before the include (`docs/makefile.md`, "Variables"):

| Variable | Required | Meaning |
|---|---|---|
| `ROBOT` | yes | name used in the marker `ROBOT_BODY_SIM=<ROBOT>-<distro>` and the token file |
| `SIM_MODES` | yes | valid sims, e.g. `mujoco issac symbolic` |
| `SIM_CONTAINER` | for container modes | container that runs the sim; the repo owns it |
| `SIM_CMD_<mode>` | for container modes | command that serves the mode inside the container |
| `PROFILE_FILE` or `SLOT` | one of them | slot of the robot; default slot 0 |
| `SIM_DEFAULT` | no | mode of `make sim` (default `mujoco`, `robot.mk:14`) |
| `SIM_OWN_MODES` | no | modes with their own `run-<mode>` etc. targets |
| `REAL_RUN`, `REAL_TERMINATE`, `REAL_STATUS`, `REAL_LOGS` | no | real-robot commands; unset = refused |
| `ROS_DISTRO` / `ROS_DISTROS` | no | default `humble` / valid `humble jazzy` (`robot.mk:16-17`) |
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

## Docs of the repo

`docs/profile.md`, `backend.md`, `hardware.md`, `ports.md`, `makefile.md`, `service.md`, `mujoco.md`, `isaac.md`, `symbolic.md`, `http_door.md`. This site summarises the first five. The Isaac, MuJoCo and HTTP-door pages were not read in depth for this site (not checked).

## Open questions found while writing

- The profile fixture `kcare.yaml` still cites `kcare_sim/...` paths; that repo is now the `sim/` part of `kcare_robot` (fixture left as is).
- The toy profile fails `profile check`: it holds only a slot, for the make fragments (see [A robot as data](profile.md#check)).
- A real launcher for `make run` without `SIM` does not exist yet; robot repos refuse it today (`mk/robot.mk:23`).
