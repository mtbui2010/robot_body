# robot_body

In the [robot as a body](https://mtbui2010.github.io/robot_agent/start/body/), this repo is the **body frame** (limits and safety reflexes), with the sim side of the **eyes**. See [Where it fits](where-it-fits.md).

`robot_body` is the **shared body** of a robot. It is a small Python package (`robot_body/`, standard library and `pyyaml`; `mujoco`, `numpy` and PIL load only where a feature needs them, `CLAUDE.md:4`) that holds what every robot needs and no robot should write twice: the robot described as data, one backend interface for real and simulated robots, a safety layer for the real robot, the sim-service core, a port formula and shared `make` commands.

!!! warning "Nothing here ran on a real robot"
    The repo forbids it: tests never connect to a real robot (`CLAUDE.md:31`). Every output on these pages comes from read-only commands or from a fake in-memory link. Each output shows its date. Code links open commit `5e851f2` on GitHub. Newer code, marked **not yet on GitHub**, has no link. Line numbers written as plain text are those of the local `main` on 2026-12-03.

## Why a body layer exists

The brain (`robot_agent`) decides what to do. It must not know how one robot is built, and a robot must not trust the brain to be safe. So the work is split by design (`CLAUDE.md:12-19`). The real robot is not wired this way yet, see [Where it fits](where-it-fits.md#body).

- **The brain commands.** The body has no `robot_agent` import (rule "Brain commands body").
- **The body clips.** It clips every target to the profile limits and refuses a command when a limit is missing ("Body is the last line of defence").
- **Robot repos hold the robot.** Skills, config, the real profile and the containers stay in `kcare_robot` and `aiworker_robot`; this repo has no Dockerfile.

## The big picture

Click a block to read about it. The `</>` badge opens the code.

<!--fig:overview--><figure class="fd-fig" markdown="0"><svg class="fd" role="img" aria-label="overview" width="710" height="110" viewBox="0 0 710 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">PEOPLE</text><text class="hd" x="154" y="20">BRAIN</text><text class="hd" x="298" y="20">ROBOT REPOS</text><text class="hd" x="456" y="20">BODY</text><text class="hd" x="600" y="20">WORLD</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="119.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">ask</text><path class="edge" d="M254,68.0 C276.0,68.0 276.0,68.0 298,68.0" marker-end="url(#arr)"/><rect class="lbg" x="254.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="276.0" y="71.0" text-anchor="middle">skills</text><path class="edge dash" d="M412,68.0 C434.0,68.0 434.0,68.0 456,68.0" marker-end="url(#arr)"/><rect class="lbg" x="421.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="434.0" y="71.0" text-anchor="middle">sim</text><path class="edge" d="M556,68.0 C578.0,68.0 578.0,68.0 600,68.0" marker-end="url(#arr)"/><rect class="lbg" x="553.3" y="59.0" width="49.4" height="16" rx="3"/><text class="lab" x="578.0" y="71.0" text-anchor="middle">clipped</text><a class="blk" href="#people"><title>People: details</title><rect class="nb " x="10" y="38.5" width="100" height="59" rx="6"/><text class="t" x="60.0" y="57.5" text-anchor="middle">People</text><text class="s" x="60.0" y="72.5" text-anchor="middle">apps, fleet,</text><text class="s" x="60.0" y="87.5" text-anchor="middle">teleop</text></a><a class="blk" href="#brain"><title>robot_agent: details</title><rect class="nb " x="154" y="38.5" width="100" height="59" rx="6"/><text class="t" x="204.0" y="57.5" text-anchor="middle">robot_agent</text><text class="s" x="204.0" y="72.5" text-anchor="middle">plans and</text><text class="s" x="204.0" y="87.5" text-anchor="middle">commands</text></a><a class="blk" href="#robot-repos"><title>Robot repos: details</title><rect class="nb " x="298" y="38.5" width="114" height="59" rx="6"/><text class="t" x="355.0" y="57.5" text-anchor="middle">Robot repos</text><text class="s" x="355.0" y="72.5" text-anchor="middle">skills, profile,</text><text class="s" x="355.0" y="87.5" text-anchor="middle">containers</text></a><a class="blk" href="#body"><title>robot_body: details</title><rect class="nb new" x="456" y="38.5" width="100" height="59" rx="6"/><text class="t" x="506.0" y="57.5" text-anchor="middle">robot_body</text><text class="s" x="506.0" y="72.5" text-anchor="middle">backends,</text><text class="s" x="506.0" y="87.5" text-anchor="middle">limits</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/base.py#L59-L96" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="528" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="542" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#world"><title>World: details</title><rect class="nb " x="600" y="38.5" width="100" height="59" rx="6"/><text class="t" x="650.0" y="57.5" text-anchor="middle">World</text><text class="s" x="650.0" y="72.5" text-anchor="middle">real robot</text><text class="s" x="650.0" y="87.5" text-anchor="middle">or simulator</text></a></svg></figure><!--/fig-->

*Figure: who talks to whom. The new layer is the highlighted block.*

### People {#people}

People use apps (`robotapp`), fleet tools (`robot_fleet`) and teleoperation (`robot_teleop`). They talk to the brain, not to the body. These repos are outside `robot_body`; this site does not read them (not checked).

### Brain: robot_agent {#brain}

`robot_agent` plans and sends commands. The body never imports it (`CLAUDE.md:18`, `28`). The profile page lists which brain types the profile mirrors, for example `CameraSpec` in `robot_agent/contract/bus.py:47` (`docs/profile.md`, "Mapping to robot_agent").

### Robot repos {#robot-repos}

`kcare_robot` and `aiworker_robot` use this repo in their Makefiles and sim code, not yet in the skills that move a real robot. Both Makefiles include `robot_body`'s `mk/robot.mk` and `mk/run_verdict.mk` (`kcare_robot/Makefile`, `aiworker_robot/Makefile`, read on 2026-12-03). `symbolic_robot` has a test that runs the backend conformance suite on its own world (`symbolic_robot/tests/test_robot_body_backend.py`); that was found by `grep`, not read in depth. Whether every robot repo has finished the move is **not checked**. These repos hold the skills, the real profile and the containers.

### Body: robot_body {#body}

This repo. Four parts, one per page of this site:

| Part | Page | Code |
|---|---|---|
| RobotProfile: the robot as data | [A robot as data](profile.md) | `robot_body/profile/` |
| One backend interface, five implementations | [Backends](backends.md) | `robot_body/backend/` |
| Safety layer of the real robot | [Safety on the real robot](safety.md) | `robot_body/backend/hardware.py`, `safety.py` |
| Port formula and shared `make run` | [Ports and make run](ports-and-run.md) | `robot_body/ports/`, `mk/` |

Also here, listed in the [Reference](reference.md#more): the sim-service core, an HTTP door and arm kinematics.

Code: [robot_body/backend/base.py:L59-L96](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/base.py#L59-L96)

### World {#world}

The world is either the real robot (to be reached through a `Transport` that the robot repo writes) or a simulator engine (MuJoCo, Isaac) or a symbolic world. The body talks to all of them through the same interface. The real transport does not exist in this repo (`docs/hardware.md`, first paragraph).

## Next

New to the repo? Read [A robot as data](profile.md) first, then [Backends](backends.md). Adding a robot? Go to [Add a robot](add-a-robot.md). Looking up a command? See the [Reference](reference.md).

!!! note "Open question: second profile fixture"
    `docs/profile.md` says the second robot's older profile had `action.dim = 17` while its MJCF has 19 actuators; the fixture records 19 joints. Not decided here.
