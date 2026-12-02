# RobotProfile

The robot as data: one file per robot, the single source of truth for the sim AND the real robot.
Code: `robot_body/profile/` (schema.py, loader.py, check.py). Check a file: `python -m robot_body.profile check FILE [--json]`
(exit 0 = ok, 1 = broken; `--json` prints the loaded profile as sorted json, same bytes every run).

## Format
Every value is a fact `{value, source, ref}` (the format of the older real-robot profile):
- `source: sourced`, `ref` = file:line or URL it was read from.
- `source: assumed`, `ref` = the note (why, what is unknown). `value: null` = unknown: the feature stays off, never guessed.

```yaml
name: demo
extends: base.yaml            # optional: child overrides per key; joints/cameras merge by name
joints:                       # ORDER = /joint_states order (the index is part of the contract)
  - {name: lift, kind: prismatic, unit: m, lower: {value: 0.1, source: sourced, ref: "x.xml:9"}, upper: ..., home: ...,
     max_velocity: ..., max_step: ..., gain: ...}      # last three optional
poses: {folded: {lift: 0.2}}  # named poses beyond home (plain numbers, must stay inside the limits)
cameras: [{name: cam, topic: {...}, size_wh: {...}}]
contract: {joint_states_topic: {...}, command_topic: {...}, ros_profiles: {...}}   # all facts
ports: {slot: {...}}          # slot of the ports formula (docs/ports.md)
capabilities: [camera]
allow_assumed_limits: false   # the real-robot backend refuses assumed limits unless this is true
```

Units are SI: `rad` for `revolute`, `m` for `prismatic` (anything else is rejected).

## Rules (check_profile)
Rejects: duplicate joint names; lower >= upper; home outside limits; a pose naming an unknown joint or leaving the limits;
a fact without `source`, with an unknown source, or without ref/note; unknown unit or kind; kind/unit mismatch;
a non-finite number; a non-positive max_velocity/max_step. `load_profile` raises `ProfileError` with ALL reasons.

## `extends`
Path relative to the file. Dicts merge per key; a fact is replaced as a whole (a new value never keeps the parent's
ref); `joints` and `cameras` merge by `name` (parent order first, new names appended); a cycle or a missing file is an error.

## Mapping to robot_agent (no duplicates)
robot_agent's bus (`robot_agent/contract/bus.py`) carries ONLY transport data (topic names, queue); it has no joint table,
limits, home or gains. The profile therefore adds them and only references the rest.

| RobotProfile field | robot_agent equivalent | Note |
|---|---|---|
| `cameras[].name`, `topic` | `CameraSpec.name`, `.topic` (contract/bus.py:47) | same names; the profile adds the source |
| `cameras[].size_wh` | `CameraSpec.size_wh` (contract/bus.py:47) | same meaning, here with a source |
| `contract.joint_states_topic` | `JointStateSpec.topic` (contract/bus.py:67) | same string |
| `contract.command_topic` | `CommandChannelSpec.topic` (contract/bus.py:82) | same string |
| `contract.ros_profiles` | `connect/ros/profiles/<distro>.yaml` | referenced BY NAME; types and QoS stay there |
| `joints[].name` order | `JointState.names` (contract/bus.py:75) | the order a robot reports |
| `joints[].lower/upper/home/max_*/gain` | none | new: limits, home pose and gains had no home in the brain |
| `poses` | none | new |
| `ports.slot` | none | new (docs/ports.md) |
| `capabilities` | none (skills declare theirs in packs) | to unify later |
| `allow_assumed_limits` | none | new: safety flag read by the real-robot backend |

## To unify later
- `CameraSpec` exists twice (here as data with sources, there as a frozen dataclass): the brain could build its spec from the profile.
- Capabilities: profile names vs. pack/skill requirements.
- Joint names in a real robot vs. sim names are only equal when the same URDF is used; the profile records the sim MJCF names
  and marks the real topic/names `assumed` where the documents do not give them.
- The second robot's older profile says `action.dim = 17` (assumed); its MJCF has 19 actuators. The fixture records 19 joints
  and keeps 17 as the fact `action_dim_in_older_profile`.

## Fixtures
`tests/fixtures/profiles/`: `kcare.yaml` (11 joints, state order from the bridge), `aiworker.yaml` (19 joints), and
`broken_*.yaml` (one rule each, plus an `extends` cycle). They are test copies; the real profiles live in the robot repos.
Home of the first robot is the bridge start pose, the MJCF keyframe is the named pose `mjcf_home`. The second robot's home is
`assumed` zero (no keyframe in its MJCF). Gains are the MJCF position-actuator `kp`; max_velocity of the first robot is the
bridge sim speed (`SPEED`), not a hardware limit, so it is marked `assumed` (the real-robot backend refuses it).
