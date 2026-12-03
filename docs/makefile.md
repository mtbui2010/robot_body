# Robot Makefile: one set of commands for every robot

`mk/robot.mk` is the shared part of a robot repo's Makefile. The repo sets some variables, then includes it. Every robot
then answers to the same commands. A toy robot that uses it is in `tests/fixtures/toy_robot/Makefile`
(tested by `tests/robot_mk/`).

## Commands

| Command | Does |
|---|---|
| `make terminate <port> [<port>...]` (alias `sim-terminate`; `PORT=<n>` also works) | stop WHATEVER listens on those TCP ports on this host, in the order given; see "terminate" below |
| `make run` / `status` / `logs` | the REAL robot: runs the repo's `REAL_RUN` / `REAL_STATUS` / `REAL_LOGS` |
| `make run SIM=<mode>` (and `status`, `logs`) | the simulator of that mode; `<mode>` is one of `SIM_MODES` |
| `make sim` / `sim-status` / `sim-logs` | the same three commands with `SIM=$(SIM_DEFAULT)` unless `SIM` is given |

Rules:
- `make terminate 8202` (or `8202 8209`, or `PORT=8202`) is one command for every robot, mode and distro. There is NO default port: without one make prints
  `usage: make terminate <port> [<port>...]` and exits 2, nothing is stopped. It ignores `SIM`, `ROS_DISTRO` and `REAL_TERMINATE`, needs no
  launcher and no container tool, and runs `python -m robot_body.ports.owner kill --port <n>` (SIGTERM, SIGKILL after 5 s).
  It DELIBERATELY does not check marker or token: it stops whatever listens on that port, by the owner's decision. Take care
  with the port number (the real robot has its own port). `run` keeps its own safe restart (ours only) and never calls it.
  Ports are the numeric extra goals (1..65535; 0, 65536 or more, or a non-number is refused with exit 2 before anything is stopped;
  a non-numeric extra goal is the parse error `terminate takes port numbers`). Only those numbers get a no-op target: there is no
  catch-all `%:` rule, so a typo such as `make instal` still fails.
- A sim starts only with an explicit `SIM=<mode>` or a `sim*` goal. `ROS_DISTRO` never implies a sim.
- No `SIM` and no hook for the goal: make stops while it reads the Makefile, before any recipe, with
  `real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<m1|m2|...> or make sim`
  (the list is the robot's `SIM_MODES`). `REAL_STATUS` and `REAL_LOGS` work like the other two: set = run, unset = this refusal.
  The real commands are echoed (no `@`) so the operator sees what runs. A multi-line `REAL_*` prints like a plain recipe,
  one line per command; a `\`-continuation survives when the value is text (command line), but GNU make folds it itself inside
  a `define` body, so write one command per line there.
  Nothing runs: no docker, no port tool, no kill. (Make reports a failed parse as exit status 2; it is non-zero, as needed.)
- A wrong `SIM` stops with `unknown SIM=x: valid: <SIM_MODES>` for every goal (even `make help SIM=x`), before any container
  check; `SIM_CONTAINER` is required only for a valid container mode. A wrong `ROS_DISTRO` (with a sim) stops with
  `unknown ROS_DISTRO=x: valid: <ROS_DISTROS>`; that check applies only to the goals of the table, so `make help` works.
- A container sim (the default kind) is `terminate by port, ours only -> ensure the container -> start`, from `mk/sim_ctl.mk`.
  The API port, ROS domain and slot come from the profile through `robot_body.ports`. If the port is held by a process that
  does not carry our marker and launch token (for example the real robot on 8200), the restart step of `run` reports `refused`,
  the command fails and nothing else runs. `run` never terminates a foreign process.

## Variables the robot repo sets (before the include)

| Variable | Required | Meaning |
|---|---|---|
| `ROBOT` | yes | name used in the marker `ROBOT_BODY_SIM=<ROBOT>-<distro>` and the token file |
| `SIM_MODES` | yes | the valid sims, e.g. `mujoco issac symbolic` |
| `SIM_CONTAINER` | for container modes | container that runs the sim (may use `$(ROS_DISTRO)`; the repo owns it) |
| `SIM_CMD_<mode>` | for container modes | command that serves the mode inside the container |
| `PROFILE_FILE` or `SLOT` | one of them | slot of the robot (profile `ports.slot`, or a number); default slot 0 |
| `SIM_DEFAULT` | no | the mode of `make sim` (default `mujoco`) |
| `SIM_OWN_MODES` | no | modes that bring their own targets `run-<mode>`, `terminate-<mode>`, `status-<mode>`, `logs-<mode>`; no container needed |
| `REAL_RUN`, `REAL_STATUS`, `REAL_LOGS` | no | commands of the real robot (unset: refused as above). `REAL_TERMINATE` is no longer read: `make terminate <port>` replaces it (a repo that still sets it is not broken) |
| `ROS_DISTRO` / `ROS_DISTROS` | no | default `humble` / valid `humble jazzy` |
| `PY`, `DOCKER`, `RUN_PORT`, `ROS_DOMAIN`, `TERMINATE_PREFIX`, `LOG_LINES` | no | see `mk/sim_ctl.mk`; `DOCKER=echo` makes a dry test |
| `ROBOT_BODY_DIR` | no | how a robot repo finds `robot_body` (the include path is `$(ROBOT_BODY_DIR)/mk/robot.mk`). `robot.mk` never reads or sets it, and never touches the repo's own `BODY_DIR` (`sim_ctl.mk` uses a private `SIM_CTL_BODY_DIR`) |

Fragments it includes: `mk/sim_guard.mk` (`IS_RUNNING`, `SIM_GUARDED`, `DOCKER`, available to the repo's own mode files) and,
for container modes, `mk/sim_ctl.mk` (the sim API port is `ports show --mode $(SIM)`; its targets are under the prefix `simctl-`; `CTL_PREFIX`, `SLOT_ARG` and `DOCKER` are its
new hooks, defaults unchanged). `python -m robot_body.ports show --profile FILE --distro D --field api` reads the slot from a profile.

## A robot with a real launcher and several sims

```make
ROBOT = toy
PROFILE_FILE = profile/toy.yaml
SIM_MODES = mujoco issac symbolic
SIM_DEFAULT = mujoco
SIM_CONTAINER = toy_sim_$(ROS_DISTRO)
SIM_CMD_mujoco = toy-serve --mode mujoco       # started in the container by simctl
SIM_CMD_issac  = toy-serve --mode issac
SIM_OWN_MODES  = symbolic                      # host process: the repo writes run-symbolic ... itself
REAL_RUN       = ./real/launch.sh start        # later, when the HardwareBackend transport exists
include $(ROBOT_BODY_DIR)/mk/robot.mk
```
Extra build targets (images, installs) stay in the repo's own `mk/<mode>.mk`; those files may use `IS_RUNNING` and `SIM_GUARDED`.

## Migration

Steps for each robot repo (do them on a branch of that repo):
1. Add the variables above to the Makefile; keep the repo's `mk/mujoco.mk`, `mk/issac.mk` (declare them in `SIM_OWN_MODES` while they hold the run logic).
2. Delete the repo's own `run: terminate run-$(SIM)` dispatch, `SIM_GOALS`, the `sim*` aliases and the "no launcher" check; `robot.mk` has them.
3. Put the repo's real-robot commands (when they exist) in `REAL_*`.
4. Keep `make test` / `ci` and the install targets as they are.
5. Move a mode to the shared container flow later, when its run logic is only `terminate -> ensure -> start`: drop it from `SIM_OWN_MODES` and give `SIM_CMD_<mode>`.
6. Check with `make -n run`, `make -n run SIM=<mode>`, `make -n sim`, `make -n run SIM=bogus`, `make -n run ROS_DISTRO=jazzy`.

### aiworker_robot

Before (`Makefile` + `mk/common.mk`): about 60 lines of dispatch and checks.
```make
include mk/common.mk                 # SIM_MODES, SIM_GOALS, NO_LAUNCHER, SIM/ROS_DISTRO checks, ROBOT/PROFILE checks
include mk/mujoco.mk
-include $(ISSAC_MK)
run: terminate run-$(SIM)
terminate: terminate-$(SIM)
status: status-$(SIM)
logs: logs-$(SIM)
sim: run
sim-terminate: terminate            # ...and sim-status, sim-logs
```
After:
```make
ROBOT = ffw_bg2
SIM_MODES = mujoco issac
SIM_DEFAULT = mujoco
SIM_OWN_MODES = mujoco issac         # their run-<mode> targets stay in mk/mujoco.mk, mk/issac.mk
ROS_DISTRO ?= humble
include mk/common.mk                 # keeps only: ROS_ENV release file, PROFILE_DIR check, DOCKER, PY, VENV
include mk/mujoco.mk
-include $(ISSAC_MK)
include $(ROBOT_BODY_DIR)/mk/robot.mk
# REAL_RUN ... stay unset until the real launcher exists
```
Keep the repo's own `ROS_DISTRO` file check (`sim/docker/ros/*.env`); it supplies the pins, `robot.mk` only checks the name.

### kcare_robot

Before: `mk/part.mk` picks `PART=robot|sim` per call; the sim part (`mk/sim.mk`) implies `SIM=mujoco` from `ROS_DISTRO=<d>`
and defaults to `symbolic`; `sim_alias.mk` adds `sim-*`.
```make
include mk/part.mk
ifeq ($(PART),sim)
include mk/sim.mk
else
# ... the robot part ...
endif
include mk/sim_alias.mk
```
After: the real/sim split is the dispatch of `robot.mk`; the robot-only targets (install, test, ...) are plain targets.
```make
ROBOT = kcare
SIM_MODES = symbolic mujoco issac
SIM_DEFAULT = symbolic               # kcare's old default; make sim = symbolic
SIM_OWN_MODES = symbolic mujoco issac
include mk/symbolic.mk               # run-symbolic ... (the symbolic part of mk/sim.mk)
include mk/mujoco.mk
include mk/issac.mk
include $(ROBOT_BODY_DIR)/mk/robot.mk
# robot-only targets: install, test, ci ... (no PART switch). Remove: mk/part.mk, mk/sim_alias.mk and the implied-SIM rule.
```
Behaviour changes to tell users: `make run` (no SIM) is now the real robot (refused until `REAL_RUN` exists); the sim needs
`SIM=<mode>` or `make sim`; `ROS_DISTRO=jazzy` alone no longer starts a sim; `make test SIM=symbolic` stays in the repo
(the shared part only owns run/terminate/status/logs and the `sim*` goals).

## Tests

`tests/robot_mk/test_robot_mk.py` (golden `make -n` with `DOCKER=echo`): no SIM with and without hooks, `SIM=mujoco`, `make sim`,
bad `SIM`, bad `ROS_DISTRO`, `ROS_DISTRO` alone, an own mode, and a foreign listener on the API port (a helper process that
listens on a free port: the run is refused and the helper is still alive).

## The run guard
A robot repo's `run` restarts its OWN previous run silently (marker, token or pid logic). When the port is held by something else it
calls `python -m robot_body.ports.owner kill --port <n> --ask` (needs `PYTHONPATH` of robot_body, like `make terminate`): the
holder is described (pid, user, process, command, docker container), a person at a terminal answers `s`/`y` to stop it or Enter to
cancel (exit 4), and a script without a terminal never kills (exit 1, prints `make terminate <port>`) unless `YES=1` or `--yes`
is given. Details: `docs/ports.md`. `make terminate <port>` itself stays unconditional.

## The run verdict (`mk/run_verdict.mk`)
`make run` ends with one line, and that line is checked, not hoped for:
```
RUNNING <robot> <mode>: API http://<host>:<port>, <other ports>, <note>, log <path>, stop: make terminate <ports>
FAILED <robot> <mode>: <reason>, log <run log>[, server log <path>]        (non-zero exit)
FINISHED <robot> <mode>: ...                                               (a one-shot that already ended well)
```
- The repo's Makefile sets `RUN_ROBOT`, includes this file near the top and puts the rest inside `ifndef RUN_VERDICT_WRAP`.
  The goal `run` (`RUN_VERDICT_GOALS`) then starts `make run` again under `python -m robot_body.ports.verdict`, so a failure
  anywhere (a parse-time refusal, an install step, the port guard, a cancel) ends with `FAILED`. Output, prompts and Ctrl-C work
  as before (a terminal stays a terminal for the inner make); the whole run is copied to `run/last-run-<mode>.log`.
- The inner make writes what to check: `define RUN_SPEC` (keys `robot mode api also* note line* check* log stop timeout`),
  then `$(RUN_VERDICT_WRITE)` at the end. Checks: `http URL`, `tcp HOST PORT`, `probe CMD` (0 ready, 3 finished, 2 failed with
  the reason as last line, else not yet). Nothing declared = `FAILED`. The wait is bounded (`timeout`, `RUN_VERDICT_TIMEOUT=<s>`).
- A server that stays in the foreground adds `start=` (text of the launch) and `after=` (text that says the port is open):
  `RUNNING` is printed while it runs, and `FAILED` when it ends (also after a stop on purpose). A server slower than
  `timeout` gets a `FAILED ... still running` line and, if it comes up later, its `RUNNING` line after that.
- The tool never harms the run it watches: an unwritable or full log is given up, the copied output is limited to 5 MB
  (the verdict lines are always appended), and Ctrl-C ends the wait for the ports.
- A mode without a port (a viewer) uses `robot_body/ports/view_probe.sh <pid file> <result json> <log>`: `FINISHED` after the
  last step of a headless one-shot, `RUNNING` only for a window (`--gui`) with its result, else `FAILED` with the last log line.
- Not wrapped: dry runs, `RUN_VERDICT=0`, several goals at once, a machine without `python3`.
- After a `FAILED` line GNU make still prints its own `make: *** [...] Error <n>` line; it cannot be switched off.
