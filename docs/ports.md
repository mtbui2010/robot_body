# Ports and run conventions

One slot per robot, one offset per ROS distro, one offset per sim mode.
Pure code in `robot_body/ports/`; no network, no containers.

## Formula
Slot `s` (0..9), distro offset `d` (humble 0, jazzy 1), sim-mode offset `m` (mujoco 0, issac 1, symbolic 2;
`isaac` is the same as `issac`):

| Value | Formula | Slot 0 | Slot 1 |
|---|---|---|---|
| real robot API port | 8200 + 10s (no distro, no mode) | 8200 | 8210 |
| sim API port | 8201 + 10s + m (no distro) | mujoco 8201, issac 8202, symbolic 8203 | 8211, 8212, 8213 |
| proof port | 8101 + 10s + d | 8101 / 8102 | 8111 / 8112 |
| scene port | 9001 + 10s + d | 9001 / 9002 | 9011 / 9012 |
| ROS domain | 31 + 20s + d | 31 / 32 | 51 / 52 |
| proof domain | 41 + 20s + d | 41 / 42 | 61 / 62 |

The sim API port follows the MODE, not the distro: humble and jazzy of the same mode share it, so one robot runs
one sim of a mode at a time (ROS domains still differ per distro). The real robot has one port whatever the distro.
Slot 10 is refused: the ROS domain would pass 232. The robot repo's profile says its slot
(`ports: {slot: n}`); the registry holds no robot names.

## Commands
- `python -m robot_body.ports show --slot S --distro D [--mode mujoco|issac|symbolic] [--field real|api|proof|scene|ros_domain|proof_domain] [--json]` (`--mode` defaults to mujoco; it only moves `api`)
- `python -m robot_body.ports check [--assign NAME=SLOT]... [--robot-file profile.yaml]...` exits 1 on a clash
  (two robots on one slot, bad slot, or a formula value reused).

## Terminate by port: `terminate` (ours only, used by `run`) and `kill` (any listener, `make terminate`)
`robot_body/ports/owner.py`:
- `may_terminate(cmdline, marker)` is the pure decision: true only if `marker` is exactly one element of
  `cmdline` (argv followed by `KEY=value` env entries). A substring, an empty marker, an empty or non-list
  command line all give False.
- `python -m robot_body.ports.owner kill --port P [--grace S] [--dry-run]` is what `make terminate P` runs. It stops WHATEVER
  listens on P: no marker, no token (the owner's explicit decision; `run` never uses it). It prints one line per listener, sends
  SIGTERM, waits up to S seconds (default 5) for the port to close, then SIGKILLs the survivors. Exit 0 = nothing listened or the
  port is free at the end; 1 = a listener survived or could not be signalled (another user or root: no sudo, no docker fallback);
  3 = the port is taken by a process whose /proc entries are unreadable. `--dry-run` prints what it would send and sends nothing.
  A process started with `docker exec` in a host-network container is visible on the host and is found like any other.
- `listener_pids(port)`, `process_argv(pid)`, `process_environ(pid)` are the `/proc` building blocks (public, so a robot repo with its
  own stop policy reuses them instead of copying the scan).
- `python -m robot_body.ports.owner terminate --port P --marker M [--dry-run]` finds the listener through
  `/proc` (Linux only), asks `may_terminate`, then sends SIGTERM. A foreign listener is reported as `refused`
  with exit code 1. A listener whose `/proc` entries are unreadable is treated as foreign.
- The robot repo starts its sim with the marker in the environment (`-e ROBOT_BODY_SIM=<robot>-<distro>`);
  `mk/sim_ctl.mk` does this in `start`.
- A marker alone is not proof: a foreign process may have inherited the variable or got the string as an argument.
  So `start` also makes a fresh random LAUNCH TOKEN (`owner newtoken --file run/<robot>-<distro>.token`, owner-only file)
  and hands it to the sim as `ROBOT_BODY_LAUNCH=<token>`; `terminate --token-file F` stops only a listener that carries
  the marker AND that token in its own environment. A missing or empty token file means nothing is ours.
- A port that is taken by a process this user cannot read (another user, root, a proxy) is reported as
  `unknown owner` with exit code 3, never as "nothing listening"; the restart step of `run` stops there. A refusal is exit 1.
  A `kill` that is not permitted is reported as `refused`, not raised.
- A sim started with `docker exec -d` runs as root in its container, so the host cannot read its environment. The robot
  repo then sets `TERMINATE_PREFIX='docker exec $(SIM_CONTAINER)'` so that `terminate` runs inside the container
  (robot_body must be importable there, and the token file path must be visible there).

## Make fragment `mk/sim_ctl.mk`
Included or used with `-f` by a robot repo. The robot repo owns the container and sets `SIM_CONTAINER` (required),
`SIM_CMD` (what serves the sim inside it), and optionally `ROBOT`, `SLOT` (default 0), `ROS_DISTRO` (default humble).

| Target | Does |
|---|---|
| `run` | `terminate`, then `ensure`, then `start` (in this order) |
| `terminate` | stop the listener on the API port if it carries our marker (the restart step of `run`; the shared `make terminate <port>` is separate, see docs/makefile.md) |
| `ensure` | check the container runs (it is brought up by the robot repo, not here) |
| `start` | `docker exec -d` the sim with the marker and the ROS domain |
| `status` / `logs` | `docker ps` / `docker logs` for `SIM_CONTAINER` |

### `mk/sim_guard.mk` (for a repo whose sim runs a scene script in its container)
Defines `IS_RUNNING` and `$(call SIM_GUARDED,<action>,<message>)`: run `$(SCENE_CALL) <action>` only when `SIM_CONTAINER`
runs, else print the message. The robot repo sets `SIM_CONTAINER`, `SCENE_CALL` (and `DOCKER`). aiworker_robot uses it for
its `terminate-mujoco`, `status-mujoco`, `logs-mujoco` (their `make -n` output is unchanged).

Tests use `make -n` only; nothing is stopped or started. Default sim API port of slot 0: 8201 (mujoco), 8202 (issac), 8203 (symbolic); the real robot is on 8200.

## The run guard: `owner kill --port P --ask [--yes] [--grace S]`
Used by a robot repo at the step where a run finds its port held by a process that is NOT its own. The repo's own previous run
is still restarted silently by its marker/pid logic; only a foreign holder reaches the guard.
- No listener: exit 0, nothing printed.
- Otherwise one block per listener: `port P: pid N user U process COMM`, `  command: ...` (about 100 chars) and, when
  `/proc/<pid>/cgroup` shows a docker container, `  container: NAME` (from `docker ps`, the 12-char id if docker cannot name it;
  a missing or failing docker never fails the guard).
- stdin and stderr are a tty: it asks `stop it and continue? [s/y = stop, Enter = cancel]`. `s` or `y` (any case) stops it like plain
  `kill` (SIGTERM, grace, SIGKILL) and exits 0 when the port is free; anything else exits 4 (`cancelled by the user`), nothing killed.
- Not a tty: it never asks and never kills; it prints the block and `to stop it: make terminate <port>  (or YES=1 to stop without
  asking)` and exits 1. `--yes` or the environment `YES=1`/`true` stops without asking.
- A holder whose /proc entries are unreadable: exit 3, nothing killed. Plain `kill` without `--ask` is unchanged.

## A shell whose group is not yours (`newgrp docker`)
Linux shows `/proc/<pid>/fd` only when uid and gid both match, so such a shell cannot see your own listeners.
`kill`, `kill --ask` and `terminate` then run themselves once more under your login group (`sg <group>`, no password)
and say so in one line. A listener of another user (root) is still reported as `unknown owner` and left alone.
When it stays unreadable, the tool prints the socket's uid and yours with the `sudo` commands to
look and stop it. Typical case: your uid is not 1000 while a container process runs as uid 1000.
