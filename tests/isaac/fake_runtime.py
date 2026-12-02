"""A stand-in for the Isaac Lab runtime: same methods, no engine (used by the isaac tests and the conformance case)."""

PHYSICS_DT = 1.0 / 64.0  # a binary fraction, so n steps add up exactly


class FakeRuntime:
    """Records every call; joints jump to their target on a step (ideal PD), extra joints exist."""

    def __init__(self, names, urdf_limits=None, physics_dt=PHYSICS_DT):
        self.names = list(names)  # articulation joints, in the engine's own order
        self.urdf_limits = urdf_limits or {}  # what the URDF says (the profile is checked against it)
        self.dt = physics_dt
        self.calls = []  # (method, argument) in call order
        self.pos = {}
        self.target = {}
        self.running = True

    def start_app(self, headless):
        self.calls.append(("start_app", headless))

    def read_limits(self, urdf):
        self.calls.append(("read_limits", str(urdf)))
        return dict(self.urdf_limits)

    def build_world(self, urdf, out_dir, home, groups):
        self.calls.append(("build_world", {"home": dict(home), "groups": groups}))
        self.pos = {name: home.get(name, 0.0) for name in self.names}  # the engine starts at the default pose
        self.target = dict(self.pos)  # the PD target is the home pose until commanded
        self.home = dict(self.pos)

    def joint_names(self):
        return list(self.names)

    def joint_positions(self):
        return dict(self.pos)

    def set_position_targets(self, targets):
        self.calls.append(("set_position_targets", dict(targets)))
        self.target.update(targets)

    def physics_dt(self):
        return self.dt

    def step_once(self):
        self.calls.append(("step_once", None))
        self.pos.update(self.target)  # ideal drive: reached in one step

    def reset(self):
        self.calls.append(("reset", None))
        self.pos = dict(self.home)
        self.target = dict(self.home)

    def is_running(self):
        return self.running

    def close(self):
        self.calls.append(("close", None))
        self.running = False
