---
hide:
  - navigation
---

# Where it fits

In the body, this repo is the **body frame**: the robot written down as data (joints, limits), one interface to move it, and the safety reflexes that say no. It also holds the camera plumbing of the **eyes**, today for simulators.

<figure style="overflow-x:auto"><svg class="fd" role="img" aria-label="The robot as a body" width="770" height="233.2" viewBox="0 0 770 233.2"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">SENSES</text><text class="hd" x="166" y="20">BRAIN</text><text class="hd" x="330" y="20">NERVES</text><text class="hd" x="488" y="20">SKILLS</text><text class="hd" x="646" y="20">BODY</text><path class="edge" d="M122,68.0 C144.0,68.0 144.0,68.0 166,68.0" marker-end="url(#arr)"/><rect class="lbg" x="128.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="144.0" y="71.0" text-anchor="middle">asks</text><path class="edge" d="M226.0,97.5 L226.0,154.2" marker-end="url(#arr)"/><rect class="lbg" x="202.2" y="116.85" width="55.6" height="16" rx="3"/><text class="lab" x="230.0" y="128.85" text-anchor="middle">consults</text><path class="edge" d="M286,68.0 C308.0,68.0 308.0,68.0 330,68.0" marker-end="url(#arr)"/><rect class="lbg" x="286.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="308.0" y="71.0" text-anchor="middle">orders</text><path class="edge" d="M444,68.0 C466.0,68.0 466.0,68.0 488,68.0" marker-end="url(#arr)"/><rect class="lbg" x="447.5" y="59.0" width="37.0" height="16" rx="3"/><text class="lab" x="466.0" y="71.0" text-anchor="middle">calls</text><path class="edge" d="M545.0,97.5 L545.0,161.7" marker-end="url(#arr)"/><rect class="lbg" x="533.6" y="120.6" width="30.8" height="16" rx="3"/><text class="lab" x="549.0" y="132.6" text-anchor="middle">uses</text><path class="edge dash" d="M602,68.0 C624.0,68.0 624.0,68.0 646,68.0" marker-end="url(#arr)"/><rect class="lbg" x="611.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="624.0" y="71.0" text-anchor="middle">sim</text><path class="edge" d="M703.0,97.5 L703.0,161.7" marker-end="url(#arr)"/><rect class="lbg" x="694.7" y="120.6" width="24.6" height="16" rx="3"/><text class="lab" x="707.0" y="132.6" text-anchor="middle">has</text><a class="blk" href="https://mtbui2010.github.io/robot_agent/start/body/#senses"><title>Senses, voice: details</title><rect class="nb " x="10" y="38.5" width="112" height="59" rx="6"/><text class="t" x="66.0" y="57.5" text-anchor="middle">Senses, voice</text><text class="s" x="66.0" y="72.5" text-anchor="middle">robotapp</text><text class="s" x="66.0" y="87.5" text-anchor="middle">talks to people</text></a><a class="blk" href="https://mtbui2010.github.io/robot_agent/start/body/#brain"><title>Brain: details</title><rect class="nb " x="166" y="38.5" width="120" height="59" rx="6"/><text class="t" x="226.0" y="57.5" text-anchor="middle">Brain</text><text class="s" x="226.0" y="72.5" text-anchor="middle">robot_agent</text><text class="s" x="226.0" y="87.5" text-anchor="middle">commands</text></a><a class="blk" href="https://mtbui2010.github.io/robot_agent/start/body/#understanding"><title>Understanding: details</title><rect class="nb " x="166" y="154.2" width="120" height="74" rx="6"/><text class="t" x="226.0" y="173.2" text-anchor="middle">Understanding</text><text class="s" x="226.0" y="188.2" text-anchor="middle">embodiplan</text><text class="s" x="226.0" y="203.2" text-anchor="middle">vision, language,</text><text class="s" x="226.0" y="218.2" text-anchor="middle">speech servers</text></a><a class="blk" href="https://mtbui2010.github.io/robot_agent/start/body/#nerves"><title>Nerves: details</title><rect class="nb " x="330" y="38.5" width="114" height="59" rx="6"/><text class="t" x="387.0" y="57.5" text-anchor="middle">Nerves</text><text class="s" x="387.0" y="72.5" text-anchor="middle">robot_agent</text><text class="s" x="387.0" y="87.5" text-anchor="middle">bus, connections</text></a><a class="blk" href="https://mtbui2010.github.io/robot_agent/start/body/#skills"><title>Skills: details</title><rect class="nb " x="488" y="38.5" width="114" height="59" rx="6"/><text class="t" x="545.0" y="57.5" text-anchor="middle">Skills</text><text class="s" x="545.0" y="72.5" text-anchor="middle">kcare_robot</text><text class="s" x="545.0" y="87.5" text-anchor="middle">aiworker_robot</text></a><a class="blk" href="https://mtbui2010.github.io/robot_agent/start/body/#vla"><title>VLA skill: details</title><rect class="nb " x="488" y="161.7" width="114" height="59" rx="6"/><text class="t" x="545.0" y="180.7" text-anchor="middle">VLA skill</text><text class="s" x="545.0" y="195.7" text-anchor="middle">vlaserve</text><text class="s" x="545.0" y="210.7" text-anchor="middle">practised motion</text></a><a class="blk" href="https://mtbui2010.github.io/robot_agent/start/body/#body"><title>Body frame: details</title><rect class="nb new" x="646" y="38.5" width="114" height="59" rx="6"/><text class="t" x="703.0" y="57.5" text-anchor="middle">Body frame</text><text class="s" x="703.0" y="72.5" text-anchor="middle">robot_body</text><text class="s" x="703.0" y="87.5" text-anchor="middle">limits, reflexes</text></a><a class="blk" href="https://mtbui2010.github.io/robot_agent/start/body/#eyes"><title>Eyes: details</title><rect class="nb new" x="646" y="161.7" width="114" height="59" rx="6"/><text class="t" x="703.0" y="180.7" text-anchor="middle">Eyes</text><text class="s" x="703.0" y="195.7" text-anchor="middle">cameras and</text><text class="s" x="703.0" y="210.7" text-anchor="middle">sensors</text></a></svg></figure>

*Figure: the whole body. The two highlighted blocks are this repo. A block opens its explanation on the [central page](https://mtbui2010.github.io/robot_agent/start/body/).*

!!! warning "What the dashed line means"
    The skills reach `robot_body` through **simulator and test code only**. No skill that moves a real robot goes through it today (checked by `grep` for `robot_body` imports in the robot repos, 2026-12-03). The reflexes below are built and tested on a fake link; they do not yet protect a real robot.

## Body frame {#body}

The [Brain](https://mtbui2010.github.io/robot_agent/start/body/#brain) decides, [Skills](https://mtbui2010.github.io/robot_agent/start/body/#skills) say how to do a task, and the body frame bounds what the joints may do. It never imports the brain.

Who uses it today (read from each repo's `main`, 2026-12-03):

| Repo | What it takes from `robot_body` |
|---|---|
| `kcare_robot` | Isaac sim: backend, profile and service core. MuJoCo sim: the service core only with `HOUSE_CORE=1` (default off). Makefile: `mk/robot.mk`, the port tools and the run verdict |
| `aiworker_robot` | sim code: the HTTP door, kinematics and the motion manager. Makefile: `mk/robot.mk`, ports and the run verdict |
| `symbolic_robot` | a test that runs the backend conformance suite on its world |
| `robot_agent` | no import |

`kcare_robot` has its own launcher for `make run` on the real robot (`mk/real.mk`); it does not go through `HardwareBackend`.

## Reflexes {#reflexes}

A reflex acts without asking the brain. `HardwareBackend` has four:

| Reflex | When | What happens |
|---|---|---|
| **disarmed** | from the start, until `arm()` | every command is refused, nothing is sent |
| **clip** | every accepted command | the target is limited to one step from the real position, then to the joint limits |
| **watchdog** | armed, and no command or fresh state for `watchdog_s` | the next call sends a hold, disarms and is refused |
| **estop** | someone calls `estop()` | disarms, latches and sends a hold; `clear_estop()` then `arm()` to go on |

Two limits of these reflexes:

- The watchdog is not a background timer. It is checked at the next call.
- Estop is a software hold, not a power cut. A real transport must stop the robot on its own when the link drops (`docs/hardware.md`, "Real transport must").

Simulators have less: they refuse bad values and clip to the joint limits, with no arming, watchdog or estop.

### Try it safely {#try}

This runs the real safety layer on a `FakeTransport`, in memory. No robot, ROS or network is touched.

```bash
python3 website/tools/hardware_demo.py     # from the repo root
```

Part of the output (run on 2026-12-03; the log lines that start with `refused:` are left out):

```text
armed after connect: False
1. before arm()                    asked {'j1': 0.1} -> REFUSED: disarmed: call arm() first; sent []
2. armed, 0 s after arming         asked {'j1': 0.5} -> sent {'j1': 0.0}
3. 0.2 s later, big jump           asked {'j1': 5.0} -> sent {'j1': 0.2}
```

The whole output, line by line: [Safety on the real robot](safety.md#demo).

## Eyes {#eyes}

The cameras belong to the [Eyes](https://mtbui2010.github.io/robot_agent/start/body/#eyes). What this repo holds:

- `camera_frame(name)` on a backend, only when it declares the `camera` capability. The MuJoCo, Isaac and fake backends can; the symbolic one never does.
- `CameraPublisher` (`robot_body/service/camera.py`): sends sim camera frames to the ROS side at a fixed rate of sim time.
- `HttpDoor` (`robot_body/door/http_door.py`): serves `GET /snapshot.png` and `POST /camera/<name>`.
- The profile lists the cameras; an unknown size stays unknown and the fake backend refuses to guess a frame.

`HardwareBackend` has **no camera** (`capabilities` is empty). Real cameras are handled outside this repo.

## Where to go next {#next}

- This repo in detail: [Home](index.md), [A robot as data](profile.md), [Backends](backends.md).
- The other parts: [Nerves](https://mtbui2010.github.io/robot_agent/start/body/#nerves), [Practice room](https://mtbui2010.github.io/robot_agent/start/body/#practice) (the simulators).
