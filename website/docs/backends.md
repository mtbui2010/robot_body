# Backends: one interface

A *backend* is whatever moves joints: MuJoCo, Isaac, a symbolic world, a fake for tests, or the real robot. The body gives all of them **one interface**, so the code above (the service core, the brain) does not change when the engine changes. Code: `robot_body/backend/`; docs: `docs/backend.md`.

<!--fig:backends--><figure class="fd-fig" markdown="0"><svg class="fd" role="img" aria-label="backends" width="577" height="462" viewBox="0 0 577 462"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">CALLER</text><text class="hd" x="158" y="20">ONE INTERFACE</text><text class="hd" x="309" y="20">IMPLEMENTATIONS</text><text class="hd" x="467" y="20">LINK</text><path class="edge" d="M114,156.0 C136.0,156.0 136.0,156.0 158,156.0" marker-end="url(#arr)"/><rect class="lbg" x="111.3" y="147.0" width="49.4" height="16" rx="3"/><text class="lab" x="136.0" y="159.0" text-anchor="middle">targets</text><path class="edge" d="M265,156.0 C287.0,156.0 287.0,68.0 309,68.0" marker-end="url(#arr)"/><rect class="lbg" x="259.2" y="103.0" width="55.6" height="16" rx="3"/><text class="lab" x="287.0" y="115.0" text-anchor="middle">same API</text><path class="edge" d="M265,156.0 C287.0,156.0 287.0,156.0 309,156.0" marker-end="url(#arr)"/><path class="edge" d="M265,156.0 C287.0,156.0 287.0,244.0 309,244.0" marker-end="url(#arr)"/><path class="edge" d="M265,156.0 C287.0,156.0 287.0,332.0 309,332.0" marker-end="url(#arr)"/><path class="edge" d="M265,156.0 C287.0,156.0 287.0,420.0 309,420.0" marker-end="url(#arr)"/><rect class="lbg" x="259.2" y="279.0" width="55.6" height="16" rx="3"/><text class="lab" x="287.0" y="291.0" text-anchor="middle">same API</text><path class="edge" d="M423,420.0 C445.0,420.0 445.0,420.0 467,420.0" marker-end="url(#arr)"/><rect class="lbg" x="420.3" y="411.0" width="49.4" height="16" rx="3"/><text class="lab" x="445.0" y="423.0" text-anchor="middle">clipped</text><a class="blk" href="#service-core"><title>Service core: details</title><rect class="nb " x="10" y="126.5" width="104" height="59" rx="6"/><text class="t" x="62.0" y="145.5" text-anchor="middle">Service core</text><text class="s" x="62.0" y="160.5" text-anchor="middle">tick: command,</text><text class="s" x="62.0" y="175.5" text-anchor="middle">clip, step</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/service/core.py#L6-L32" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="86" y="118.5" width="28" height="15" rx="3"/><text class="ct" x="100" y="130.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#interface"><title>Backend: details</title><rect class="nb new" x="158" y="126.5" width="107" height="59" rx="6"/><text class="t" x="211.5" y="145.5" text-anchor="middle">Backend</text><text class="s" x="211.5" y="160.5" text-anchor="middle">state, targets,</text><text class="s" x="211.5" y="175.5" text-anchor="middle">close</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/base.py#L59-L96" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="237" y="118.5" width="28" height="15" rx="3"/><text class="ct" x="251" y="130.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#sims"><title>MuJoCo: details</title><rect class="nb " x="309" y="46.0" width="114" height="44" rx="6"/><text class="t" x="366.0" y="65.0" text-anchor="middle">MuJoCo</text><text class="s" x="366.0" y="80.0" text-anchor="middle">sim, lazy import</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/mujoco.py#L50-L60" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="395" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="409" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#sims"><title>Isaac: details</title><rect class="nb " x="309" y="134.0" width="114" height="44" rx="6"/><text class="t" x="366.0" y="153.0" text-anchor="middle">Isaac</text><text class="s" x="366.0" y="168.0" text-anchor="middle">sim, lazy import</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/isaac.py#L21-L30" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="395" y="126.0" width="28" height="15" rx="3"/><text class="ct" x="409" y="138.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#sims"><title>Symbolic: details</title><rect class="nb " x="309" y="214.5" width="114" height="59" rx="6"/><text class="t" x="366.0" y="233.5" text-anchor="middle">Symbolic</text><text class="s" x="366.0" y="248.5" text-anchor="middle">skills, no</text><text class="s" x="366.0" y="263.5" text-anchor="middle">physics</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/symbolic.py#L27-L40" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="395" y="206.5" width="28" height="15" rx="3"/><text class="ct" x="409" y="218.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#fake"><title>Fake: details</title><rect class="nb " x="309" y="302.5" width="114" height="59" rx="6"/><text class="t" x="366.0" y="321.5" text-anchor="middle">Fake</text><text class="s" x="366.0" y="336.5" text-anchor="middle">ideal joints,</text><text class="s" x="366.0" y="351.5" text-anchor="middle">records calls</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/fake.py#L22-L40" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="395" y="294.5" width="28" height="15" rx="3"/><text class="ct" x="409" y="306.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#hardware"><title>Hardware: details</title><rect class="nb stop" x="309" y="398.0" width="114" height="44" rx="6"/><text class="t" x="366.0" y="417.0" text-anchor="middle">Hardware</text><text class="s" x="366.0" y="432.0" text-anchor="middle">safety layer</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/hardware.py#L13-L35" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="395" y="390.0" width="28" height="15" rx="3"/><text class="ct" x="409" y="402.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#hardware"><title>Transport: details</title><rect class="nb " x="467" y="398.0" width="100" height="44" rx="6"/><text class="t" x="517.0" y="417.0" text-anchor="middle">Transport</text><text class="s" x="517.0" y="432.0" text-anchor="middle">injected link</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/backend/transport.py#L7-L30" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="539" y="390.0" width="28" height="15" rx="3"/><text class="ct" x="553" y="402.0" text-anchor="middle">&lt;/&gt;</text></a></svg></figure><!--/fig-->

*Figure: the service core calls one interface; five classes implement it. Hardware is orange because it is the only one that can hurt something.*

## The interface {#interface}

Three base classes in `robot_body/backend/base.py` (`docs/backend.md`, "Classes"):

| Class | Adds | Line |
|---|---|---|
| `Backend` | `capabilities`, `require(cap)`, `joint_state()`, `set_joint_targets()`, `camera_frame(name)`, `close()` | `base.py:59-96` |
| `SimBackend(Backend)` | `load_world(profile, world)`, `step(dt)`, `sim_time()`, `reset()` | `base.py:99-120` |
| `HardwareBackend(Backend)` | `connect()`, `arm()`, `disarm()`, `estop()`, `is_armed` | `base.py:122-146` |

Input: joint targets by name, in SI units (rad, m, s). Output: `joint_state()` returns every profile joint, in profile order, as floats (positions only; velocity and effort are not in the interface yet, `docs/backend.md`, "Units"). Errors are `Unsupported`, `NotLoaded` and `Refused(reason)`.

A backend declares what it can do in `capabilities` (`camera`, `physics`, `skills`, `symbolic_state`, `realtime_clock`; `robot_body/capabilities.py:5`). If a profile needs a capability the backend lacks, `load_world` raises `Unsupported`: a feature is never faked (`base.py:63-73`).

Code: [robot_body/backend/base.py:L59-L96](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/base.py#L59-L96)

## Service core {#service-core}

`ServiceCore(backend, ros_port, profile).tick(dt)` is what every sim service shares: take the newest command, clip it, `set_joint_targets`, `step(dt)`, publish the state in profile order (`robot_body/service/core.py:6-32`, `docs/service.md`). It imports no ROS and no engine. The ROS side is an injected `RosPort`; the real one lives in the robot repo's container.

Code: [robot_body/service/core.py:L6-L32](https://github.com/mtbui2010/robot_body/blob/main/robot_body/service/core.py#L6-L32)

## Simulators {#sims}

| Backend | Class | Note |
|---|---|---|
| MuJoCo | `MuJoCoBackend` (`mujoco.py:50`) | imports the engine lazily (`mujoco.py:25`) |
| Isaac | `IsaacBackend` (`isaac.py:21`) | a fixed-step engine: `step(dt)` may advance less than `dt`, so it returns the seconds really advanced (`docs/backend.md`, "Fixed-step engines") |
| Symbolic | `SymbolicBackend` (`symbolic.py:27`) | a skill world, no physics; the world is injected as a `SymbolicWorld` protocol (`symbolic.py:14`) |

Rule: no engine is imported at import time, so the package loads where the engine is not installed (`CLAUDE.md:27`, enforced by `tests/test_lint.py`).

Code: [robot_body/backend/mujoco.py:L50-L60](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/mujoco.py#L50-L60)

## Fake {#fake}

`FakeBackend(with_camera=False)` has ideal joints and records its `calls`; `FakeBackend.minimal()` has no camera (`robot_body/backend/fake.py:22-40`). Tests use it for everything that is not about an engine. A camera frame from the fake is `gray8`; a real camera must say `rgb8` (`docs/backend.md`, "Frames").

Code: [robot_body/backend/fake.py:L22-L40](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/fake.py#L22-L40)

## Hardware {#hardware}

`HardwareBackend` (`robot_body/backend/hardware.py:13`) is the real robot behind a safety layer. It never opens a link itself: it talks through an injected `Transport` (`transport.py:7-30`: `open`, `close`, `send`, `read_state`, `now`). This repo ships only `FakeTransport`; the real transport is written in the robot repo (`docs/hardware.md`). What the safety layer does is the next page: [Safety on the real robot](safety.md).

Code: [robot_body/backend/hardware.py:L13-L35](https://github.com/mtbui2010/robot_body/blob/main/robot_body/backend/hardware.py#L13-L35)

## Rules every backend follows {#rules}

From `docs/backend.md`, "Rules every backend follows":

- `joint_state()` returns every profile joint, in profile order, as floats.
- An unknown joint name or a non-finite value gives `Refused`, and **nothing** of that call is applied.
- Targets are clipped to the profile limits (the body is the last line of defence).
- `load_world` puts joints at `home` and time at 0; calling it again resets.
- `camera_frame` raises `Unsupported` without the `camera` capability.
- `close()` twice is fine; other use after close raises `BackendError`; use before load raises `NotLoaded`.
- The same calls give the same output.

## Conformance suite {#conformance}

One set of tests runs on **every** backend: `tests/conformance/`. A backend joins by adding a file `tests/conformance/factories_<name>.py` that exports `CASES = [Case("name", make, world, with_camera)]`. The loader picks up every such file (`tests/conformance/conftest.py:18-28`) and each test runs once per case.

Run on 2026-12-03 (python of the `kcare_mujoco` conda env, which has pytest and MuJoCo; no robot, no network):

```text
$ python -m pytest tests/conformance -q
122 passed, 37 skipped in 1.16s
```

Seven cases are collected, 15 tests each: `fake`, `fake_camera`, `mujoco`, `mujoco_camera`, `symbolic`, `isaac_fake_runtime`, `isaac_real`. The 37 skips are tests that need a capability the backend does not declare; the only allowed skip is `needs(backend, cap)` (`docs/backend.md`, "Conformance suite"). I did not list which cases skip which tests (not checked).

Hardware is not in this suite. It has its own tests with a fake transport (`tests/hardware/`), and `tests/integration/` runs the fake and hardware backends on profiles built by `load_profile` from the fixtures.

Code: [tests/conformance/conftest.py:L18-L28](https://github.com/mtbui2010/robot_body/blob/main/tests/conformance/conftest.py#L18-L28)
