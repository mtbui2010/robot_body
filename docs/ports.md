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
- `python -m robot_body.ports.owner terminate --port P --marker M [--dry-run]` finds the listener through
  `/proc` (Linux only), asks `may_terminate`, then sends SIGTERM. A foreign listener is reported as `refused`
  with exit code 1. A listener whose `/proc` entries are unreadable is treated as foreign.
- The robot repo starts its sim with the marker in the environment (`-e ROBOT_BODY_SIM=<robot>-<distro>`);
  `mk/sim_ctl.mk` does this in `start`.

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

Tests use `make -n` only; nothing is stopped or started. Default API port for kcare-style use: 8001 (humble), 8002 (jazzy).
