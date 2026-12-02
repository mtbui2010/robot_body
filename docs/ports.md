# Ports and run conventions

One slot per robot, one offset per ROS distro. Pure code in `robot_body/ports/`; no network, no containers.

## Formula
Slot `s` (0..9), distro offset `d` (humble 0, jazzy 1):

| Value | Formula | Slot 0 humble / jazzy | Slot 1 humble / jazzy |
|---|---|---|---|
| API port | 8001 + 10s + d | 8001 / 8002 | 8011 / 8012 |
| proof port | 8101 + 10s + d | 8101 / 8102 | 8111 / 8112 |
| scene port | 9001 + 10s + d | 9001 / 9002 | 9011 / 9012 |
| ROS domain | 31 + 20s + d | 31 / 32 | 51 / 52 |
| proof domain | 41 + 20s + d | 41 / 42 | 61 / 62 |

Slot 10 is refused: the API range would reach the proof range (and the ROS domain would pass 232).
The robot repo's profile says its slot (`ports: {slot: n}`); the registry holds no robot names.

## Commands
- `python -m robot_body.ports show --slot S --distro D [--field api|proof|scene|ros_domain|proof_domain] [--json]`
- `python -m robot_body.ports check [--assign NAME=SLOT]... [--robot-file profile.yaml]...` exits 1 on a clash
  (two robots on one slot, bad slot, or a formula value reused).

## Terminate by port (never kill what is not ours)
`robot_body/ports/owner.py`:
- `may_terminate(cmdline, marker)` is the pure decision: true only if `marker` is exactly one element of
  `cmdline` (argv followed by `KEY=value` env entries). A substring, an empty marker, an empty or non-list
  command line all give False.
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
  `unknown owner` with exit code 3, never as "nothing listening"; `make terminate` stops there. A refusal is exit 1.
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
| `terminate` | stop the listener on the API port if it carries our marker |
| `ensure` | check the container runs (it is brought up by the robot repo, not here) |
| `start` | `docker exec -d` the sim with the marker and the ROS domain |
| `status` / `logs` | `docker ps` / `docker logs` for `SIM_CONTAINER` |

### `mk/sim_guard.mk` (for a repo whose sim runs a scene script in its container)
Defines `IS_RUNNING` and `$(call SIM_GUARDED,<action>,<message>)`: run `$(SCENE_CALL) <action>` only when `SIM_CONTAINER`
runs, else print the message. The robot repo sets `SIM_CONTAINER`, `SCENE_CALL` (and `DOCKER`). aiworker_robot uses it for
its `terminate-mujoco`, `status-mujoco`, `logs-mujoco` (their `make -n` output is unchanged).

Tests use `make -n` only; nothing is stopped or started. Default API port for kcare-style use: 8001 (humble), 8002 (jazzy).
