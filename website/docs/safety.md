# Safety on the real robot

The brain may be wrong. A network may drop. A limit may be missing. For the real robot, `HardwareBackend` (`robot_body/backend/hardware.py`) puts a safety layer between the brain's command and the robot's link. Rules and reasons: `docs/hardware.md`. Pure rules: `robot_body/backend/safety.py` (no I/O, no clock of its own).

!!! warning "Not in use on a real robot yet"
    No robot repo builds a `HardwareBackend` today (`grep`, 2026-12-03). See [Where it fits](where-it-fits.md#reflexes).

!!! warning "Never a real robot"
    This repo ships only `FakeTransport` (`robot_body/backend/transport.py:30`). A lint test, `tests/hardware/test_no_link.py`, forbids robot, ROS, network and serial imports. Everything below ran on the fake, in memory.

<!--fig:safety--><figure class="fd-fig" markdown="0"><svg class="fd" role="img" aria-label="safety" width="704" height="198" viewBox="0 0 704 198"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">BRAIN</text><text class="hd" x="154" y="20">GATE</text><text class="hd" x="305" y="20">CHECK</text><text class="hd" x="449" y="20">CLIP</text><text class="hd" x="594" y="20">LINK</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="119.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">ask</text><path class="edge" d="M261,68.0 C283.0,68.0 283.0,68.0 305,68.0" marker-end="url(#arr)"/><rect class="lbg" x="264.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="283.0" y="71.0" text-anchor="middle">armed</text><path class="edge" d="M405,68.0 C427.0,68.0 427.0,68.0 449,68.0" marker-end="url(#arr)"/><rect class="lbg" x="408.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="427.0" y="71.0" text-anchor="middle">valid</text><path class="edge" d="M550,68.0 C572.0,68.0 572.0,68.0 594,68.0" marker-end="url(#arr)"/><rect class="lbg" x="556.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="572.0" y="71.0" text-anchor="middle">safe</text><path class="edge dash" d="M261,156.0 C427.5,156.0 427.5,68.0 594,68.0" marker-end="url(#arr)"/><rect class="lbg" x="412.1" y="103.0" width="30.8" height="16" rx="3"/><text class="lab" x="427.5" y="115.0" text-anchor="middle">hold</text><path class="edge dash" d="M550,156.0 C572.0,156.0 572.0,68.0 594,68.0" marker-end="url(#arr)"/><rect class="lbg" x="556.6" y="103.0" width="30.8" height="16" rx="3"/><text class="lab" x="572.0" y="115.0" text-anchor="middle">hold</text><a class="blk" href="#command"><title>Command: details</title><rect class="nb " x="10" y="46.0" width="100" height="44" rx="6"/><text class="t" x="60.0" y="65.0" text-anchor="middle">Command</text><text class="s" x="60.0" y="80.0" text-anchor="middle">joint targets</text></a><a class="blk" href="#disarmed"><title>Armed?: details</title><rect class="nb stop" x="154" y="46.0" width="107" height="44" rx="6"/><text class="t" x="207.5" y="65.0" text-anchor="middle">Armed?</text><text class="s" x="207.5" y="80.0" text-anchor="middle">starts disarmed</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/hardware.py#L105-L112" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="233" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="247" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#validate"><title>Validate: details</title><rect class="nb " x="305" y="38.5" width="100" height="59" rx="6"/><text class="t" x="355.0" y="57.5" text-anchor="middle">Validate</text><text class="s" x="355.0" y="72.5" text-anchor="middle">real finite</text><text class="s" x="355.0" y="87.5" text-anchor="middle">numbers</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/base.py#L24-L44" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="377" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="391" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#clip"><title>Clip: details</title><rect class="nb new" x="449" y="38.5" width="101" height="59" rx="6"/><text class="t" x="499.5" y="57.5" text-anchor="middle">Clip</text><text class="s" x="499.5" y="72.5" text-anchor="middle">step, then</text><text class="s" x="499.5" y="87.5" text-anchor="middle">limits</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/safety.py#L56-L68" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="522" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="536" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#send"><title>Transport: details</title><rect class="nb " x="594" y="46.0" width="100" height="44" rx="6"/><text class="t" x="644.0" y="65.0" text-anchor="middle">Transport</text><text class="s" x="644.0" y="80.0" text-anchor="middle">send</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/transport.py#L7-L30" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="666" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="680" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#estop"><title>Estop: details</title><rect class="nb stop" x="154" y="134.0" width="107" height="44" rx="6"/><text class="t" x="207.5" y="153.0" text-anchor="middle">Estop</text><text class="s" x="207.5" y="168.0" text-anchor="middle">latched hold</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/hardware.py#L83-L92" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="233" y="126.0" width="28" height="15" rx="3"/><text class="ct" x="247" y="138.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#watchdog"><title>Watchdog: details</title><rect class="nb stop" x="449" y="134.0" width="101" height="44" rx="6"/><text class="t" x="499.5" y="153.0" text-anchor="middle">Watchdog</text><text class="s" x="499.5" y="168.0" text-anchor="middle">silence = hold</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/safety.py#L71-L85" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="522" y="126.0" width="28" height="15" rx="3"/><text class="ct" x="536" y="138.0" text-anchor="middle">&lt;/&gt;</text></a></svg></figure><!--/fig-->

*Figure: the path of one command. Orange blocks can stop it. Dashed arrows are the hold that estop and the watchdog send by themselves.*

## The path of a command

### Command {#command}

A caller sends `{joint: target}` through `set_joint_targets` (`hardware.py:105`). The backend is already connected; it reads the robot's real state through the `Transport`.

### Armed? Disarmed first {#disarmed}

The backend **starts disarmed**. Every command is refused with `Refused("disarmed: call arm() first")` and nothing is sent, until `arm()` (`hardware.py:105-112`). `arm()` is itself refused while an estop is latched (`hardware.py:66-74`). Why: connecting to a robot must never make it move.

Code: [robot_body/backend/hardware.py:L105-L112](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/hardware.py#L105-L112)

### Validate {#validate}

Values must be real finite numbers. A string (even `'0.1'`), a bool, `None`, a list or a `NaN` is refused, never coerced (`validate_targets`, `robot_body/backend/base.py:24-44`). A command is validated as a whole: if one joint is bad, nothing is sent.

Code: [robot_body/backend/base.py:L24-L44](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/base.py#L24-L44)

### Clip: step first, then limits {#clip}

Each target is clipped twice (`safety.py:56-68`): first to `last ± step`, where `step = min(max_step, max_velocity * dt)` and `dt` is the time since arming or the last send; then to `[lower, upper]`. The position limit has the last word. `last` is the **real** position just read from the robot, never the last command. A missing limit is refused, never guessed (`safety.py:18-26`).

```python
def clip_target(joint, target, last, dt, allow_assumed):
    ...
    lower = _limit_value(joint.lower, joint.name, "lower", allow_assumed)
    upper = _limit_value(joint.upper, joint.name, "upper", allow_assumed)
    step = max_step_for(joint, dt, allow_assumed)
    if last < lower - step or last > upper + step:  # too far outside to be pulled back in a step
        raise refusal(f"joint {joint.name!r}: position {last} is outside [{lower}, {upper}]")
    stepped = min(max(target, last - step), last + step)  # per-command step limit
    return min(max(stepped, lower), upper)  # the position limit has the last word
```

Because `dt` is time since arming, a first command right after arming cannot move the robot (`docs/hardware.md`, "Rules").

Code: [robot_body/backend/safety.py:L56-L68](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/safety.py#L56-L68)

#### Assumed limits {#assumed}

A limit whose source is not exactly `sourced` counts as assumed and is refused unless the profile sets `allow_assumed_limits: true`; only a real YAML bool `true` counts, the string `"true"` does not (`hardware.py:27`, `safety.py:18-26`). See [A robot as data](profile.md#facts).

### Send {#send}

Only now does anything leave the process: `self._transport.send(clipped)` (`hardware.py:115`). The real transport (not in this repo) must also hold or cut power on its own if the link drops: the backend watchdog is the second line, not the first (`docs/hardware.md`, "Real transport must").

Code: [robot_body/backend/transport.py:L7-L30](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/transport.py#L7-L30)

### Watchdog {#watchdog}

While armed, if no valid command and no fresh state arrive within `watchdog_s`, the next call sends the last read positions as a hold, disarms, and is refused (`hardware.py:157-164`; the timer is `Watchdog`, `safety.py:71-85`). Only a valid, accepted, non-empty command feeds it, so a stream of bad commands cannot keep the robot alive (`docs/hardware.md`).

Code: [robot_body/backend/safety.py:L71-L85](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/safety.py#L71-L85)

### Estop {#estop}

`estop()` disarms at once, latches, and sends a hold (`hardware.py:83-88`). Re-arming needs `clear_estop()` and then `arm()` (`hardware.py:90-92`). The flags are set before the hold is sent, so they hold even if the transport fails.

Code: [robot_body/backend/hardware.py:L83-L92](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/hardware.py#L83-L92)

## A real run on the fake {#demo}

`website/tools/hardware_demo.py` (written for this site) builds one joint `j1` (limits -1..1 rad, 1 rad/s, demo numbers, not a robot) on a `FakeTransport` and drives the real `HardwareBackend`. Run on 2026-12-03:

```text
$ python3 website/tools/hardware_demo.py      # "refused: ..." log lines left out
armed after connect: False
1. before arm()                    asked {'j1': 0.1} -> REFUSED: disarmed: call arm() first; sent []
2. armed, 0 s after arming         asked {'j1': 0.5} -> sent {'j1': 0.0}
3. 0.2 s later, big jump           asked {'j1': 5.0} -> sent {'j1': 0.2}
4. a string value                  asked {'j1': '0.1'} -> REFUSED: joint 'j1': target must be a real number, got '0.1'; sent []
5. after 2 s of silence            asked {'j1': 0.1} -> REFUSED: watchdog: no command or state within 1.0 s, disarmed; sent [{'j1': 0.0}]
armed after watchdog: False
armed after estop: False | estopped: True
arm() while latched -> REFUSED: arm: estop is latched, call clear_estop() first
after clear_estop() + arm(): True
all sends in order: [{'j1': 0.0}, {'j1': 0.2}, {'j1': 0.0}, {'j1': 0.0}]
```

How to read it:

1. Disarmed: refused, nothing sent.
2. Armed but no time has passed: asked 0.5, sent 0.0 (step = velocity x 0 s).
3. 0.2 s later asked 5.0: sent 0.2 (1 rad/s x 0.2 s). Without the step limit it would be 5.0, and the position limit alone would give 1.0.
4. A string is refused.
5. After 2 s of silence the watchdog sends a hold (the robot sits at 0.0 in this fake, so the hold is 0.0) and disarms.
6. Estop disarms and latches; `arm()` is refused until `clear_estop()`. The last two `0.0` sends are the watchdog hold and the estop hold.

The fake robot does not move by itself, so the "real position" stays 0.0 here.

The same rules are tests. Run on 2026-12-03 with the `kcare_mujoco` conda python (has pytest):

```text
$ python -m pytest tests/hardware -q
76 passed in 0.05s
```

`tests/hardware/test_safety.py` has one test per rule, for example `test_starts_disarmed_and_refuses_commands`, `test_watchdog_expiry_disarms_and_holds`, `test_estop_disarms_and_latches`, `test_assumed_limit_refused_unless_allowed`.

## Loosening needs the owner

Raising a limit, effort or gain needs the owner's confirmation; tightening is free (`CLAUDE.md:20`, `docs/hardware.md`, last line).

!!! note "Not checked"
    How `kcare_robot` or `aiworker_robot` will write their real `Transport` is not checked. `kcare_robot` has its own launcher for the real robot (`mk/real.mk`) that does not use `HardwareBackend`; `aiworker_robot` has none, so its `make run` without `SIM` is refused (see [Ports and make run](ports-and-run.md#dispatch)).
