# A robot as data

A robot is described by **one YAML file**, the `RobotProfile`. It is the single source of truth for the simulator and for the real robot (`docs/profile.md`, first lines). Joint limits, home pose and gains live here and nowhere else in the body. The loader is `robot_body/profile/`.

## Every value says where it came from {#facts}

Each value is a *fact*: `{value, source, ref}` (`robot_body/profile/schema.py:17-31`).

- `source: sourced`: `ref` is a file and line or a URL where the value was read.
- `source: assumed`: `ref` is a note that says why and what is unknown.
- `value: null`: unknown. The feature stays off; nothing is guessed (`docs/profile.md`, "Format").

The point: a number nobody measured can never look like a measured one. The real-robot backend refuses an `assumed` limit unless the profile sets `allow_assumed_limits: true` (see [Safety](safety.md#assumed)).

Code: [robot_body/profile/schema.py:L17-L31](https://github.com/mtbui2010/robot_body/blob/main/robot_body/profile/schema.py#L17-L31)

## Check a profile {#check}

`python -m robot_body.profile check FILE` loads a file and prints `ok` or every broken rule; exit code 0 = ok, 1 = broken (`robot_body/profile/__main__.py:12-40`). It only reads. The loader raises one error that lists **all** reasons (`robot_body/profile/loader.py:18-31`), and the rules are in `check_profile` (`robot_body/profile/check.py:10-27`): duplicate names, `lower >= upper`, home outside limits, a fact without a source, unknown unit, and more.

Output of a real run on 2026-12-03 (test copies from `tests/fixtures/profiles/`):

```text
$ python3 -m robot_body.profile check tests/fixtures/profiles/kcare.yaml
ok kcare: 11 joints
$ python3 -m robot_body.profile check tests/fixtures/profiles/aiworker.yaml
ok aiworker: 19 joints
$ python3 -m robot_body.profile check tests/fixtures/profiles/broken_lower_ge_upper.yaml
FAIL tests/fixtures/profiles/broken_lower_ge_upper.yaml: joint a: lower 1.0 must be below upper -1.0     (exit 1)
$ python3 -m robot_body.profile check tests/fixtures/profiles/broken_no_source.yaml
FAIL tests/fixtures/profiles/broken_no_source.yaml: joint a: lower: missing source (sourced or assumed)  (exit 1)
```

!!! note "The toy profile is not a full profile"
    `tests/fixtures/toy_robot/profile/toy.yaml` has only `name` and `ports.slot`, because the make fragments read only the slot. `check` rejects it (run 2026-12-03): `profile: no joints` and `ports: slot: missing source`. This is expected for that file; it is a test input for `make`, not a robot.

Code: [robot_body/profile/check.py:L10-L27](https://github.com/mtbui2010/robot_body/blob/main/robot_body/profile/check.py#L10-L27)

## Count what is sourced and what is guessed {#counts}

`website/tools/profile_facts.py` (written for this site) counts the facts of the first fixture. Run on 2026-12-03:

```text
$ python3 website/tools/profile_facts.py tests/fixtures/profiles/kcare.yaml
kcare: 11 joints, 55 joint facts, 44 sourced, 11 assumed
  assumed lift_joint.max_velocity = 0.08  (kcare_sim/sim/scripts/house_bridge.py:71 (SPEED: the sim motion speed,)
  assumed head_joint1.max_velocity = 1.0  (kcare_sim/sim/scripts/house_bridge.py:71 (SPEED: the sim motion speed,)
  ... (9 more, all max_velocity)
```

All 11 guesses are `max_velocity`: the number is the sim speed, "not a hardware limit", so it is marked `assumed` (`docs/profile.md`, "Fixtures"). The real robot backend would refuse these joints until someone measures real limits.

!!! note "Old repo name in the fixture"
    The `ref` strings of the fixture still say `kcare_sim/...`. That repo is now the `sim/` part of `kcare_robot`. The fixture is a test copy and was not edited.

## `extends`: a child profile {#extends}

A profile can say `extends: parent.yaml` (path relative to the file). Dicts merge per key; a fact is replaced as a whole; `joints` and `cameras` merge by `name`, parent order first; a cycle or a missing file is an error (`docs/profile.md`, "extends"; merge code `robot_body/profile/loader.py:69-80`).

A real example, `website/tools/examples/kcare_slow.yaml`, changes one fact of one joint:

```yaml
name: kcare_slow
extends: ../../../tests/fixtures/profiles/kcare.yaml
joints:
- name: lift_joint
  max_velocity:
    value: 0.03
    source: assumed
    ref: "demo: a slower lift for a first test; not a hardware number"
```

Run on 2026-12-03:

```text
$ python3 -m robot_body.profile check website/tools/examples/kcare_slow.yaml
ok kcare_slow: 11 joints
$ ... check website/tools/examples/kcare_slow.yaml --json    # first joint
"max_velocity": {"ref": "demo: a slower lift ...", "source": "assumed", "value": 0.03}
```

The child has 11 joints (all inherited), and only the lift speed differs. A cycle is caught:

```text
$ python3 -m robot_body.profile check tests/fixtures/profiles/broken_cycle_a.yaml
FAIL ...broken_cycle_a.yaml: extends cycle: broken_cycle_a.yaml -> broken_cycle_b.yaml -> broken_cycle_a.yaml
```

Code: [robot_body/profile/loader.py:L69-L80](https://github.com/mtbui2010/robot_body/blob/main/robot_body/profile/loader.py#L69-L80)

## What else is in a profile {#fields}

`RobotProfile` (`robot_body/profile/schema.py:68-80`) has: `joints` (order = `/joint_states` order, so the index is part of the contract), `poses`, `cameras`, `contract` (topic names, `state_hz`), `ports` (the slot, see [Ports](ports-and-run.md#slot)), `capabilities` and `allow_assumed_limits`. Units are SI: `rad` for revolute, `m` for prismatic. The profile adds limits and gains that the brain's bus has no place for; it only references the brain's topic names (`docs/profile.md`, "Mapping to robot_agent").

!!! note "Open question: capability vocabularies"
    `docs/profile.md` ("To unify later") says three capability vocabularies exist (the pack dict, the profile names, skill requirements) and the mapping is not written. The owner has to decide; this site does not.
