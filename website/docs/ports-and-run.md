# Ports and make run

Several robots, two ROS releases and three sim modes can run on one machine. They must not collide, and the restart step of `make run` must never kill a process that is not ours. `robot_body` solves both with **one formula** and **one shared Makefile fragment**. Docs: `docs/ports.md`, `docs/makefile.md`.

## One formula for ports {#formula}

Pure code, no network: `ports_for(slot, distro, mode)` in `robot_body/ports/slots.py:19-34`. Slot `s` is 0..9; distro offset `d` is humble 0, jazzy 1; sim-mode offset `m` is mujoco 0, issac 1, symbolic 2 (`docs/ports.md`, "Formula").

<!--fig:ports--><figure class="fd-fig" markdown="0"><svg class="fd" role="img" aria-label="ports" width="428" height="286" viewBox="0 0 428 286"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">PROFILE</text><text class="hd" x="154" y="20">FORMULA</text><text class="hd" x="298" y="20">VALUES</text><path class="edge" d="M110,156.0 C132.0,156.0 132.0,156.0 154,156.0" marker-end="url(#arr)"/><rect class="lbg" x="116.6" y="147.0" width="30.8" height="16" rx="3"/><text class="lab" x="132.0" y="159.0" text-anchor="middle">slot</text><path class="edge" d="M254,156.0 C276.0,156.0 276.0,68.0 298,68.0" marker-end="url(#arr)"/><rect class="lbg" x="260.6" y="103.0" width="30.8" height="16" rx="3"/><text class="lab" x="276.0" y="115.0" text-anchor="middle">real</text><path class="edge" d="M254,156.0 C276.0,156.0 276.0,156.0 298,156.0" marker-end="url(#arr)"/><rect class="lbg" x="263.7" y="147.0" width="24.6" height="16" rx="3"/><text class="lab" x="276.0" y="159.0" text-anchor="middle">sim</text><path class="edge" d="M254,156.0 C276.0,156.0 276.0,244.0 298,244.0" marker-end="url(#arr)"/><rect class="lbg" x="263.7" y="191.0" width="24.6" height="16" rx="3"/><text class="lab" x="276.0" y="203.0" text-anchor="middle">ros</text><a class="blk" href="#slot"><title>ports.slot: details</title><rect class="nb " x="10" y="126.5" width="100" height="59" rx="6"/><text class="t" x="60.0" y="145.5" text-anchor="middle">ports.slot</text><text class="s" x="60.0" y="160.5" text-anchor="middle">one number</text><text class="s" x="60.0" y="175.5" text-anchor="middle">per robot</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/profile/check.py#L10-L27" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="82" y="118.5" width="28" height="15" rx="3"/><text class="ct" x="96" y="130.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#formula"><title>ports_for(): details</title><rect class="nb new" x="154" y="126.5" width="100" height="59" rx="6"/><text class="t" x="204.0" y="145.5" text-anchor="middle">ports_for()</text><text class="s" x="204.0" y="160.5" text-anchor="middle">slot, distro,</text><text class="s" x="204.0" y="175.5" text-anchor="middle">mode</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/ports/slots.py#L19-L34" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="226" y="118.5" width="28" height="15" rx="3"/><text class="ct" x="240" y="130.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#formula"><title>Real API: details</title><rect class="nb " x="298" y="46.0" width="120" height="44" rx="6"/><text class="t" x="358.0" y="65.0" text-anchor="middle">Real API</text><text class="s" x="358.0" y="80.0" text-anchor="middle">8200 + 10s</text></a><a class="blk" href="#formula"><title>Sim API: details</title><rect class="nb " x="298" y="134.0" width="120" height="44" rx="6"/><text class="t" x="358.0" y="153.0" text-anchor="middle">Sim API</text><text class="s" x="358.0" y="168.0" text-anchor="middle">8201 + 10s + mode</text></a><a class="blk" href="#formula"><title>ROS domain: details</title><rect class="nb " x="298" y="222.0" width="120" height="44" rx="6"/><text class="t" x="358.0" y="241.0" text-anchor="middle">ROS domain</text><text class="s" x="358.0" y="256.0" text-anchor="middle">31 + 20s + distro</text></a></svg></figure><!--/fig-->

*Figure: a profile gives the slot; the formula gives every number.*

| Value | Formula | Slot 0 | Slot 1 |
|---|---|---|---|
| real robot API | 8200 + 10s | 8200 | 8210 |
| sim API | 8201 + 10s + m | 8201 / 8202 / 8203 | 8211 / 8212 / 8213 |
| ROS domain | 31 + 20s + d | 31 / 32 | 51 / 52 |

The sim API port follows the **mode**, not the distro; the real robot has one port whatever the distro. Slot 10 is refused (`valid_slot`, `robot_body/ports/slots.py:14-16`). The registry holds no robot names.

Run on 2026-12-03 (read-only):

```text
$ python3 -m robot_body.ports show --slot 0 --distro humble --mode mujoco
real=8200 api=8201 proof=8101 scene=9001 ros_domain=31 proof_domain=41
$ python3 -m robot_body.ports show --slot 1 --distro jazzy --mode symbolic
real=8210 api=8213 proof=8112 scene=9012 ros_domain=52 proof_domain=62
$ python3 -m robot_body.ports check
(no output)                                    exit 0
$ python3 -m robot_body.ports check --assign a=0 --assign b=0
CLASH slot 0 is used by a, b                    exit 1
```

Code: [robot_body/ports/slots.py:L19-L34](https://github.com/mtbui2010/robot_body/blob/main/robot_body/ports/slots.py#L19-L34)

### Where the slot lives {#slot}

In the robot's profile: `ports: {slot: n}`, a normal fact with a source (`docs/profile.md`, "Format"; `check_profile` also checks `ports`, `robot_body/profile/check.py:26`). `python -m robot_body.ports show --profile FILE --distro D --field api` reads it. `kcare_robot/Makefile` uses that call (read 2026-12-03). In the Makefile, the toy robot uses slot 2, so its mujoco sim port is 8221 (see the output below).

Code: [robot_body/profile/check.py:L10-L27](https://github.com/mtbui2010/robot_body/blob/main/robot_body/profile/check.py#L10-L27)

## make run: one set of commands {#commands}

`mk/robot.mk` is included by a robot repo's Makefile. Every robot then answers to the same commands (`docs/makefile.md`):

| Command | Does |
|---|---|
| `make run` / `status` / `logs` | the **real** robot (`REAL_*` hooks) |
| `make run SIM=<mode>` (and the other two) | the simulator of that mode |
| `make sim` / `sim-status` / `sim-logs` | the same, with `SIM=$(SIM_DEFAULT)` |
| `make terminate <port>...` (alias `sim-terminate`) | stops **whatever** listens on those ports |

!!! warning "`make terminate` does not check ownership (not yet on GitHub)"
    It stops any process on the port, ours or not (SIGTERM, then SIGKILL after 5 s). It needs a port number and has no default. Check the number first: the real robot has its own port (`mk/robot.mk:69-88`, `docs/makefile.md`). `REAL_TERMINATE` is no longer read.

<!--fig:run--><figure class="fd-fig" markdown="0"><svg class="fd" role="img" aria-label="run" width="704" height="110" viewBox="0 0 704 110"><defs><marker id="arr" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="7" markerHeight="7" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" class="ah"/></marker></defs><text class="hd" x="10" y="20">YOU</text><text class="hd" x="154" y="20">STEP 1</text><text class="hd" x="298" y="20">STEP 2</text><text class="hd" x="449" y="20">STEP 3</text><text class="hd" x="594" y="20">RESULT</text><path class="edge" d="M110,68.0 C132.0,68.0 132.0,68.0 154,68.0" marker-end="url(#arr)"/><rect class="lbg" x="119.7" y="59.0" width="24.6" height="16" rx="3"/><text class="lab" x="132.0" y="71.0" text-anchor="middle">run</text><path class="edge" d="M254,68.0 C276.0,68.0 276.0,68.0 298,68.0" marker-end="url(#arr)"/><rect class="lbg" x="260.6" y="59.0" width="30.8" height="16" rx="3"/><text class="lab" x="276.0" y="71.0" text-anchor="middle">free</text><path class="edge" d="M405,68.0 C427.0,68.0 427.0,68.0 449,68.0" marker-end="url(#arr)"/><rect class="lbg" x="417.8" y="59.0" width="18.4" height="16" rx="3"/><text class="lab" x="427.0" y="71.0" text-anchor="middle">up</text><path class="edge" d="M550,68.0 C572.0,68.0 572.0,68.0 594,68.0" marker-end="url(#arr)"/><rect class="lbg" x="550.4" y="59.0" width="43.2" height="16" rx="3"/><text class="lab" x="572.0" y="71.0" text-anchor="middle">serves</text><a class="blk" href="#dispatch"><title>make run: details</title><rect class="nb " x="10" y="46.0" width="100" height="44" rx="6"/><text class="t" x="60.0" y="65.0" text-anchor="middle">make run</text><text class="s" x="60.0" y="80.0" text-anchor="middle">SIM=mujoco</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/mk/robot.mk#L25-L37" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="82" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="96" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#terminate"><title>terminate: details</title><rect class="nb stop" x="154" y="38.5" width="100" height="59" rx="6"/><text class="t" x="204.0" y="57.5" text-anchor="middle">terminate</text><text class="s" x="204.0" y="72.5" text-anchor="middle">our process</text><text class="s" x="204.0" y="87.5" text-anchor="middle">only</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/robot_body/ports/owner.py#L125-L143" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="226" y="30.5" width="28" height="15" rx="3"/><text class="ct" x="240" y="42.5" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#ensure"><title>ensure: details</title><rect class="nb " x="298" y="46.0" width="107" height="44" rx="6"/><text class="t" x="351.5" y="65.0" text-anchor="middle">ensure</text><text class="s" x="351.5" y="80.0" text-anchor="middle">container is up</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/mk/sim_ctl.mk#L37-L39" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="377" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="391" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#start"><title>start: details</title><rect class="nb new" x="449" y="46.0" width="101" height="44" rx="6"/><text class="t" x="499.5" y="65.0" text-anchor="middle">start</text><text class="s" x="499.5" y="80.0" text-anchor="middle">marker + token</text></a><a class="cb-link" href="https://github.com/mtbui2010/robot_body/blob/5e851f2/mk/sim_ctl.mk#L41-L45" target="_blank" rel="noopener"><title>code on GitHub</title><rect class="cb" x="522" y="38.0" width="28" height="15" rx="3"/><text class="ct" x="536" y="50.0" text-anchor="middle">&lt;/&gt;</text></a><a class="blk" href="#dispatch"><title>Sim API: details</title><rect class="nb " x="594" y="38.5" width="100" height="59" rx="6"/><text class="t" x="644.0" y="57.5" text-anchor="middle">Sim API</text><text class="s" x="644.0" y="72.5" text-anchor="middle">port 8201</text><text class="s" x="644.0" y="87.5" text-anchor="middle">(slot 0)</text></a></svg></figure><!--/fig-->

*Figure: what `make run SIM=mujoco` does, in order.*

### Dispatch: real or sim {#dispatch}

A sim starts **only** with `SIM=<mode>` or a `sim*` goal; `ROS_DISTRO` never implies one (`mk/robot.mk:37-42`, `docs/makefile.md`, "Rules"). `make run` with no `SIM` means the real robot, and with no `REAL_RUN` hook it stops while reading the Makefile, before any recipe (`mk/robot.mk:55-59`):

```text
$ cd tests/fixtures/toy_robot && make -n run          # run 2026-12-03
.../mk/robot.mk:57: *** real robot: no launcher wired yet (needs robot_body HardwareBackend transport); use SIM=<mujoco|issac|symbolic> or make sim.  Stop.
$ make -n run SIM=bogus
.../mk/robot.mk:49: *** unknown SIM=bogus: valid: mujoco issac symbolic.  Stop.
```

Nothing ran: no docker, no port tool, no kill. A mode listed in `SIM_OWN_MODES` brings its own `run-<mode>` targets (`robot.mk:108-112`); any other mode uses the container flow below (`robot.mk:113-127`).

Code: [mk/robot.mk:L25-L37](https://github.com/mtbui2010/robot_body/blob/main/mk/robot.mk#L25-L37)

### Terminate: only our process {#terminate}

For a container sim, `make run` first stops the listener on the sim port, but **only if it is ours**. The decision is a pure function, `may_terminate(cmdline, marker, token)` (`robot_body/ports/owner.py:19-34`): true only if the marker is exactly one element of the process's argv or env entries, and, when a token is given, `ROBOT_BODY_LAUNCH=<token>` is there too. A substring, an empty marker or an empty command line gives False.

- The marker is `ROBOT_BODY_SIM=<robot>-<distro>` (`mk/sim_ctl.mk:22`).
- A marker alone is not proof, since another process can inherit it. So `start` makes a fresh random **launch token** (128 random bits, owner-only file `run/<robot>-<distro>.token`) and hands it to the sim; `terminate --token-file` stops only a listener that carries both (`docs/ports.md`, "Terminate by port").
- A foreign listener is reported `refused`, exit 1, and the `make` stops. A port held by a process this user cannot read is `unknown owner`, exit 3. A free port is `nothing listening`, exit 0 (`owner.py:158-176`).

A read-only demonstration on 2026-12-03 (`--dry-run` never sends a signal; nothing listened on 8201 at that moment):

```text
$ python3 -m robot_body.ports.owner terminate --port 8201 --marker ROBOT_BODY_SIM=x --dry-run
nothing listening
```

Code: [robot_body/ports/owner.py:L125-L143](https://github.com/mtbui2010/robot_body/blob/main/robot_body/ports/owner.py#L125-L143)

When the shell's group hides your own listener (after `newgrp docker`), the tool runs itself once more under your login group (not yet on GitHub; `docs/ports.md`).

### Ensure {#ensure}

`ensure` only checks that the robot repo's container runs (`docker inspect ... | grep -q true`); the repo brings the container up, not `robot_body` (`mk/sim_ctl.mk:37-39`). No Dockerfile is in this repo (`CLAUDE.md:28`).

Code: [mk/sim_ctl.mk:L37-L39](https://github.com/mtbui2010/robot_body/blob/main/mk/sim_ctl.mk#L37-L39)

### Start {#start}

`start` writes a new token, then `docker exec -d` runs `SIM_CMD` in the container with the marker, the token and the ROS domain (`mk/sim_ctl.mk:41-45`). A real dry run (`make -n`, with `DOCKER=echo` so no docker is called), 2026-12-03, on the toy robot:

```text
$ cd tests/fixtures/toy_robot && make -n run SIM=mujoco DOCKER=echo
echo "terminate: port 8221 (only a process with ROBOT_BODY_SIM=toy-humble)"
env PYTHONPATH=<repo> python3 -m robot_body.ports.owner terminate --port 8221 --marker 'ROBOT_BODY_SIM=toy-humble' --token-file run/toy-humble.token
echo "ensure: container toy_sim_humble is running (the robot repo brings it up)"
echo inspect -f '{{.State.Running}}' toy_sim_humble | grep -q true
echo "start: toy-serve --mode mujoco in toy_sim_humble, ROS domain 71, marker ROBOT_BODY_SIM=toy-humble"
test -n 'toy-serve --mode mujoco' || { echo "SIM_CMD is not set"; exit 1; }
env PYTHONPATH=<repo> python3 -m robot_body.ports.owner newtoken --file run/toy-humble.token
echo exec -d -e 'ROBOT_BODY_SIM=toy-humble' -e ROBOT_BODY_LAUNCH=$(cat run/toy-humble.token) -e ROS_DOMAIN_ID=71 toy_sim_humble toy-serve --mode mujoco
```

Port 8221 = 8201 + 10 x 2 (slot 2); ROS domain 71 = 31 + 20 x 2. The order is fixed, so `make -j` cannot start the sim before the port is cleared (`mk/robot.mk:122-124`). **Not run:** a real `make run` inside a container (no docker was used for this site, 2026-12-03).

Code: [mk/sim_ctl.mk:L41-L45](https://github.com/mtbui2010/robot_body/blob/main/mk/sim_ctl.mk#L41-L45)

!!! note "Container sims run as root"
    A sim started with `docker exec -d` runs as root, so the host cannot read its environment. The robot repo then sets `TERMINATE_PREFIX='docker exec $(SIM_CONTAINER)'` so `terminate` runs inside the container (`docs/ports.md`, last bullets of "Terminate by port").

## The run guard {#guard}

Not yet on GitHub. When a robot repo's `run` finds its port held by a process that is **not** its own, it can call
`python -m robot_body.ports.owner kill --port <n> --ask` (`docs/ports.md`, "The run guard").

| Situation | What happens | Exit |
|---|---|---|
| nothing listens | nothing is printed | 0 |
| a person at a terminal | shows pid, user, command, container; `s` or `y` stops it, Enter cancels | 0 or 4 |
| no terminal | never kills; prints how to stop it (`YES=1` or `--yes` stops without asking) | 1 |
| holder cannot be read | nothing is killed | 3 |

`--dry-run` belongs to plain `kill`, which does not ask.

## The run verdict {#verdict}

Not yet on GitHub. A repo that includes `mk/run_verdict.mk` ends `make run` with one line, checked against its ports
or process (`docs/makefile.md`, "The run verdict"). The shapes of the line:

```text
RUNNING <robot> <mode>: API http://<host>:<port>, <other ports>, <note>, log <path>, stop: make terminate <ports>
FAILED <robot> <mode>: <reason>, log <run log>[, server log <path>]
FINISHED <robot> <mode>: ...
```

`FAILED` exits non-zero. `FINISHED` is for a one-shot run that already ended well. The run is copied to
`run/last-run-<mode>.log`. `RUN_VERDICT=0` switches the line off. The toy robot does not include it, so the outputs
on this page have no verdict line.
