# Add a robot on robot_body

You have a robot (or a simulation of one) and want it to use the shared body. You write five small things in **your own robot repo**. You do not edit `robot_body`, unless you add a backend that every robot can use. The example is the toy robot in `tests/fixtures/toy_robot/`, which `tests/robot_mk/` tests.

<!--fig:addrobot--><figure class="fd-fig" markdown="0"><svg class="fd" role="img" aria-label="addrobot" width="704" height="110" viewBox="0 0 704 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">1</text><text class="hd" x="154" y="20">2</text><text class="hd" x="299" y="20">3</text><text class="hd" x="443" y="20">4</text><text class="hd" x="587" y="20">5</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="110.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">joints</text><path class="edge" d="M255,68.0 C277.0,68.0 277.0,68.0 299,68.0" marker-end="url(#arr)"/><rect class="lbg" x="255.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="277.0" y="71.0" text-anchor="middle">tested</text><path class="edge" d="M399,68.0 C421.0,68.0 421.0,68.0 443,68.0" marker-end="url(#arr)"/><rect class="lbg" x="402.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="421.0" y="71.0" text-anchor="middle">wired</text><path class="edge" d="M543,68.0 C565.0,68.0 565.0,68.0 587,68.0" marker-end="url(#arr)"/><rect class="lbg" x="552.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="565.0" y="71.0" text-anchor="middle">run</text><a class="blk" href="#step-profile"><title>Profile: details</title><rect class="nb " x="10" y="46.0" width="100" height="44" rx="6"/><text class="t" x="60.0" y="65.0" text-anchor="middle">Profile</text><text class="s" x="60.0" y="80.0" text-anchor="middle">robot as data</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/tests/fixtures/toy_robot/profile/toy.yaml#L1-L3" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="82" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="96" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#step-backend"><title>Backend: details</title><rect class="nb " x="154" y="46.0" width="101" height="44" rx="6"/><text class="t" x="204.5" y="65.0" text-anchor="middle">Backend</text><text class="s" x="204.5" y="80.0" text-anchor="middle">engine adapter</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/tests/conformance/factories_symbolic.py#L1-L20" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="227" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="241" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#step-conformance"><title>Conformance: details</title><rect class="nb " x="299" y="46.0" width="100" height="44" rx="6"/><text class="t" x="349.0" y="65.0" text-anchor="middle">Conformance</text><text class="s" x="349.0" y="80.0" text-anchor="middle">one entry</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/tests/conformance/conftest.py#L18-L28" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="371" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="385" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#step-makefile"><title>Makefile: details</title><rect class="nb new" x="443" y="38.5" width="100" height="59" rx="6"/><text class="t" x="493.0" y="57.5" text-anchor="middle">Makefile</text><text class="s" x="493.0" y="72.5" text-anchor="middle">variables +</text><text class="s" x="493.0" y="87.5" text-anchor="middle">include</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/tests/fixtures/toy_robot/Makefile#L1-L16" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="515" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="529" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#step-checks"><title>Checks: details</title><rect class="nb " x="587" y="38.5" width="107" height="59" rx="6"/><text class="t" x="640.5" y="57.5" text-anchor="middle">Checks</text><text class="s" x="640.5" y="72.5" text-anchor="middle">profile, ports,</text><text class="s" x="640.5" y="87.5" text-anchor="middle">make -n</text></a></svg></figure><!--/fig-->

*Figure: the five steps. The Makefile is the new part you will touch most.*

Rules to keep in mind (`CLAUDE.md:25-31`): no robot names in `robot_body/`; the robot's name, skills and containers live in your repo; every number in the profile is `sourced` or `assumed`.

## 1. Write the profile {#step-profile}

One YAML file, in your repo (the repo owns the real profile, `CLAUDE.md:12-13`). Copy the shape of `tests/fixtures/profiles/kcare.yaml` or `aiworker.yaml`: a list of joints in the order of `/joint_states`, each limit a fact with a source. If you only measured some numbers, mark the others `assumed` with a note, or leave them `null`. Then check it:

```text
$ python3 -m robot_body.profile check profile/my_robot.yaml     # your file
$ python3 -m robot_body.profile check tests/fixtures/profiles/kcare.yaml   # a real run, 2026-12-03
ok kcare: 11 joints
```

Add `ports: {slot: n}` with a slot nobody else uses; `python3 -m robot_body.ports check --robot-file profile/my_robot.yaml` finds a clash (`docs/ports.md`, "Commands"). The toy robot's profile is just the slot, because only the make fragments read it:

```yaml
name: toy
ports:
  slot: 2
```

Code: [tests/fixtures/toy_robot/profile/toy.yaml:L1-L3](https://github.com/mtbui2010/robot_body/blob/main/tests/fixtures/toy_robot/profile/toy.yaml#L1-L3)

Details: [A robot as data](profile.md).

## 2. Choose or write a backend {#step-backend}

Simulating? Check first if an existing backend fits: MuJoCo, Isaac, symbolic or fake (see [Backends](backends.md#sims)). If your engine is new, subclass `SimBackend` and implement `load_world`, `joint_state`, `set_joint_targets`, `step`, `sim_time`, `reset`; follow the rules of [Backends](backends.md#rules) (clip to the profile, refuse a non-finite value, import the engine lazily). A symbolic robot injects its world; the registration of that backend is a good small example:

```python
def make_backend():
    """A SymbolicBackend that names its example skill for the capability tests."""
    backend = SymbolicBackend()
    backend.example_skill = "move"
    return backend

CASES = [Case("symbolic", make_backend, world=TinyWorld)]  # world as a factory callable
```

Real robot? Write a `Transport` (`open`, `close`, `send`, `read_state`, `now`) in your repo and pass it to `HardwareBackend`. Never send an unclipped value, bind servers on 127.0.0.1, and cut power or hold when the link drops (`docs/hardware.md`, "Real transport must"). Read [Safety on the real robot](safety.md) first.

Code: [tests/conformance/factories_symbolic.py:L1-L20](https://github.com/mtbui2010/robot_body/blob/main/tests/conformance/factories_symbolic.py#L1-L20)

## 3. Join the conformance suite {#step-conformance}

Add one file `tests/conformance/factories_<name>.py` that exports `CASES = [Case("name", make, world, with_camera)]`. The suite picks it up and runs 15 tests against your backend (`tests/conformance/conftest.py:18-28`; 15 tests per case counted from a collect-only run, 2026-12-03). A test may skip only through `needs(backend, capability)`. A backend with `skills` must also offer `call_skill`; one with `symbolic_state` must offer `symbolic_state()` (`docs/backend.md`, "Conformance suite").

Code: [tests/conformance/conftest.py:L18-L28](https://github.com/mtbui2010/robot_body/blob/main/tests/conformance/conftest.py#L18-L28)

## 4. Write a few lines of Makefile {#step-makefile}

Set the variables, then include `mk/robot.mk`. This is the whole file of the toy robot:

```make
ROBOT = toy
PROFILE_FILE = profile/toy.yaml
SIM_MODES = mujoco issac symbolic
SIM_DEFAULT = mujoco
ROS_DISTRO ?= humble
SIM_CONTAINER = toy_sim_$(ROS_DISTRO)
SIM_CMD_mujoco = toy-serve --mode mujoco
SIM_CMD_issac = toy-serve --mode issac
SIM_OWN_MODES = symbolic
ROBOT_BODY_DIR ?= $(abspath $(CURDIR)/../../..)
include $(ROBOT_BODY_DIR)/mk/robot.mk

# an own mode: the robot repo writes the four targets itself (here: host process, no container)
run-symbolic terminate-symbolic status-symbolic logs-symbolic:
	@echo "toy symbolic $(@:%-symbolic=%)"
```

(Comment lines of the original file are left out here.) What each variable means: `ROBOT` names the marker and token file; `SIM_MODES` are the valid sims; `SIM_CONTAINER` and `SIM_CMD_<mode>` say what runs where (your repo owns the container); `PROFILE_FILE` gives the slot; `SIM_OWN_MODES` are modes with your own `run-<mode>` targets. Real-robot commands go into `REAL_RUN`, `REAL_STATUS`, `REAL_LOGS`; unset means `make run` refuses (see [Ports and make run](ports-and-run.md#dispatch)). The full variable table is in the [Reference](reference.md#variables). To find `robot_body` from your repo, `kcare_robot/Makefile` uses the env value, else `import robot_body`, else `../robot_body`.

Code: [tests/fixtures/toy_robot/Makefile:L1-L16](https://github.com/mtbui2010/robot_body/blob/main/tests/fixtures/toy_robot/Makefile#L1-L16)

For a `RUNNING` or `FAILED` line at the end of `make run`, add `mk/run_verdict.mk` (see [The run verdict](ports-and-run.md#verdict)).

## 5. Check it {#step-checks}

All of these are read-only (`make -n` prints and runs nothing); run in `tests/fixtures/toy_robot` on 2026-12-03:

| Check | Result seen |
|---|---|
| `python3 -m robot_body.profile check FILE` | `ok <name>: N joints` or `FAIL` lines, exit 1 |
| `make -n run` | the "no launcher wired yet" refusal |
| `make -n run SIM=mujoco DOCKER=echo` | terminate, ensure, start lines for port 8221 |
| `make -n run SIM=bogus` | `unknown SIM=bogus: valid: mujoco issac symbolic` |
| `make -n run SIM=symbolic` | `toy symbolic run` (your own mode) |

`docs/makefile.md` ("Migration", step 6) lists the same checks plus `make -n run ROS_DISTRO=jazzy` and `make -n sim`. Then run your tests with `make test`, and the conformance suite on your backend.

!!! note "Not checked"
    No real robot repo was followed step by step for this page; the steps are the repo's own migration notes (`docs/makefile.md`, "Migration") and the toy fixture. Whether the sim sides of `kcare_robot` and `aiworker_robot` already pass the conformance suite is not checked.
