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
     max_velocity: ..., max_step: ..., gain: ..., damping: ..., effort_limit: ...}  # all optional
poses: {folded: {lift: 0.2}}  # named poses beyond home (plain numbers, must stay inside the limits)
cameras: [{name: cam, topic: {...}, size_wh: {...}}]
contract: {joint_states_topic: {...}, command_topic: {...}, ros_profiles: {...}}   # all facts
ports: {slot: {...}}          # slot of the ports formula (docs/ports.md)
capabilities: [camera]
allow_assumed_limits: false   # the real-robot backend refuses assumed limits unless this is true
```

Units are SI: `rad` for `revolute`, `m` for `prismatic` (anything else is rejected).

## Rules (check_profile)
Rejects: duplicate joint, camera, pose or in-pose joint names (case and surrounding spaces ignored: `joint1` = `Joint1 `); lower >= upper; home outside limits; a pose naming an unknown joint or leaving the limits;
a fact without `source`, with an unknown source, or without ref/note; unknown unit or kind; kind/unit mismatch;
a non-finite number; a non-positive max_velocity/max_step; a profile without joints; a capability name that is not in
`robot_body/capabilities.py`. `load_profile` raises `ProfileError` with ALL reasons. Structure errors raise at once even
with `check=False`: a duplicate `name` inside one `joints`/`cameras` list (also before an `extends` merge) and an
`allow_assumed_limits` that is not a real yaml bool (the string "false" must not turn into True).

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
| `joints[].lower/upper/home/max_*/gain/damping/effort_limit` | none | new: limits, home pose and gains had no home in the brain |
| `poses` | none | new |
| `ports.slot` | none | new (docs/ports.md) |
| `capabilities` | NOT the pack `capabilities` (robot_agent contract/manifest.py:41,159-163,206-208: a dict of hardware features, e.g. `{base: true, arms: 1, hands: [right], lift: true}`, fixture tests/fixtures/contract/manifest_kaair.yaml:5-6) | different thing: here a set of names from `robot_body/capabilities.py` that the robot needs from a BACKEND (`camera`, ...); checked against the backend at `load_world`; the pack dict stays in the pack and is not copied |
| `contract.state_hz` | none | new: the state publish rate the sim must serve (read by `robot_body.service`) |
| pack `limits` (manifest.py:41, `{payload_kg, max_object_size_m}`) | none here | different thing: body limits for planning (payload, object size), not joint limits; the profile has no field for them and does not copy them |
| pack `geometry`, `safety` (manifest.py:41) | none here | brain-side planning data; stay in the pack |
| `allow_assumed_limits` | none | new: safety flag read by the real-robot backend |

## To unify later
- `CameraSpec` exists twice (here as data with sources, there as a frozen dataclass): the brain could build its spec from the profile.
- Capabilities: three vocabularies exist: the pack dict of hardware features (robot_agent), the profile/backend names
  (`robot_body/capabilities.py`, one source, checked by `check_profile`), and skill requirements in packs. A mapping from
  pack features (e.g. `arms: 1`) to profile needs is not written; it needs the owner's decision.
- Wheeled-base pose, joint velocity/effort and a state stamp (robot_agent JointState, contract/bus.py:73-79) are not in
  `joint_state()` yet (docs/backend.md).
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
