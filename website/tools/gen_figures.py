"""Draw the block diagrams of the site and paste them into the pages; check every block link.

Run from the repo root:  python3 website/tools/gen_figures.py [--check-built SITE_DIR]
A page holds  <!--fig:NAME-->...<!--/fig-->  and this script replaces the middle with the inline SVG of FIGS[NAME].
Uses the block-diagram skill script (see FD below).
"""
import os
import re
import sys
from pathlib import Path

# where the block-diagram skill script lives: BLOCK_DIAGRAM_DIR, else a claude-kit checkout next to this repo
FD = Path(os.environ.get("BLOCK_DIAGRAM_DIR") or Path(__file__).resolve().parents[3] / "claude-kit/plugins/kit-dev/skills/block-diagram/scripts")
sys.path.insert(0, str(FD))
import fixed_diagram as fd  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]  # the robot_body checkout
DOCS = ROOT / "website" / "docs"
BASE = "https://github.com/mtbui2010/robot_body/blob/5e851f2/"  # pinned: line numbers must match it


def node(col, row, title, sub, kind="", href=None, code=None):
    """One block spec; href = section id, code = 'path#Lx-Ly'."""
    links = {k: v for k, v in (("href", href), ("code", code)) if v}
    return [col, row, title, sub, kind, links]


FIGS = {
    "overview": {  # home: the big picture
        "cols": ["PEOPLE", "BRAIN", "ROBOT REPOS", "BODY", "WORLD"],
        "nodes": {
            "p": node(0, 0, "People", "apps, fleet,\nteleop", href="#people"),
            "b": node(1, 0, "robot_agent", "plans and\ncommands", href="#brain"),
            "r": node(2, 0, "Robot repos", "skills, profile,\ncontainers", href="#robot-repos"),
            "o": node(3, 0, "robot_body", "backends,\nlimits", "new", href="#body",
                      code="robot_body/backend/base.py#L59-L96"),
            "w": node(4, 0, "World", "real robot\nor simulator", href="#world"),
        },
        "edges": [["p", "b", "ask"], ["b", "r", "skills"], ["r", "o", "sim", "dash"], ["o", "w", "clipped"]],
    },
    "backends": {  # one interface, many engines
        "cols": ["CALLER", "ONE INTERFACE", "IMPLEMENTATIONS", "LINK"],
        "nodes": {
            "s": node(0, 1, "Service core", "tick: command,\nclip, step", href="#service-core",
                      code="robot_body/service/core.py#L6-L32"),
            "i": node(1, 1, "Backend", "state, targets,\nclose", "new", href="#interface",
                      code="robot_body/backend/base.py#L59-L96"),
            "m": node(2, 0, "MuJoCo", "sim, lazy import", href="#sims",
                      code="robot_body/backend/mujoco.py#L50-L60"),
            "x": node(2, 1, "Isaac", "sim, lazy import", href="#sims",
                      code="robot_body/backend/isaac.py#L21-L30"),
            "y": node(2, 2, "Symbolic", "skills, no\nphysics", href="#sims",
                      code="robot_body/backend/symbolic.py#L27-L40"),
            "f": node(2, 3, "Fake", "ideal joints,\nrecords calls", href="#fake",
                      code="robot_body/backend/fake.py#L22-L40"),
            "h": node(2, 4, "Hardware", "safety layer", "stop", href="#hardware",
                      code="robot_body/backend/hardware.py#L13-L35"),
            "t": node(3, 4, "Transport", "injected link", href="#hardware",
                      code="robot_body/backend/transport.py#L7-L30"),
        },
        "edges": [["s", "i", "targets"], ["i", "m", "same API"], ["i", "x", ""],
                  ["i", "y", ""], ["i", "f", ""], ["i", "h", "same API"],
                  ["h", "t", "clipped"]],
    },
    "safety": {  # the path of one command to the real robot
        "cols": ["BRAIN", "GATE", "CHECK", "CLIP", "LINK"],
        "nodes": {
            "c": node(0, 0, "Command", "joint targets", href="#command"),
            "g": node(1, 0, "Armed?", "starts disarmed", "stop", href="#disarmed",
                      code="robot_body/backend/hardware.py#L105-L112"),
            "v": node(2, 0, "Validate", "real finite\nnumbers", href="#validate",
                      code="robot_body/backend/base.py#L24-L44"),
            "k": node(3, 0, "Clip", "step, then\nlimits", "new", href="#clip",
                      code="robot_body/backend/safety.py#L56-L68"),
            "t": node(4, 0, "Transport", "send", href="#send",
                      code="robot_body/backend/transport.py#L7-L30"),
            "e": node(1, 1, "Estop", "latched hold", "stop", href="#estop",
                      code="robot_body/backend/hardware.py#L83-L92"),
            "w": node(3, 1, "Watchdog", "silence = hold", "stop", href="#watchdog",
                      code="robot_body/backend/safety.py#L71-L85"),
        },
        "edges": [["c", "g", "ask"], ["g", "v", "armed"], ["v", "k", "valid"], ["k", "t", "safe"],
                  ["e", "t", "hold", "dash"], ["w", "t", "hold", "dash"]],
    },
    "ports": {  # from a profile slot to the numbers
        "cols": ["PROFILE", "FORMULA", "VALUES"],
        "nodes": {
            "p": node(0, 1, "ports.slot", "one number\nper robot", href="#slot",
                      code="robot_body/profile/check.py#L10-L27"),
            "f": node(1, 1, "ports_for()", "slot, distro,\nmode", "new", href="#formula",
                      code="robot_body/ports/slots.py#L19-L34"),
            "a": node(2, 0, "Real API", "8200 + 10s", href="#formula"),
            "b": node(2, 1, "Sim API", "8201 + 10s + mode", href="#formula"),
            "d": node(2, 2, "ROS domain", "31 + 20s + distro", href="#formula"),
        },
        "edges": [["p", "f", "slot"], ["f", "a", "real"], ["f", "b", "sim"], ["f", "d", "ros"]],
    },
    "run": {  # what make run SIM=<mode> does
        "cols": ["YOU", "STEP 1", "STEP 2", "STEP 3", "RESULT"],
        "nodes": {
            "u": node(0, 0, "make run", "SIM=mujoco", href="#dispatch",
                      code="mk/robot.mk#L25-L37"),
            "t": node(1, 0, "terminate", "our process\nonly", "stop", href="#terminate",
                      code="robot_body/ports/owner.py#L125-L143"),
            "e": node(2, 0, "ensure", "container is up", href="#ensure",
                      code="mk/sim_ctl.mk#L37-L39"),
            "s": node(3, 0, "start", "marker + token", "new", href="#start",
                      code="mk/sim_ctl.mk#L41-L45"),
            "r": node(4, 0, "Sim API", "port 8201\n(slot 0)", href="#dispatch"),
        },
        "edges": [["u", "t", "run"], ["t", "e", "free"], ["e", "s", "up"], ["s", "r", "serves"]],
    },
    "addrobot": {  # the five things a robot repo writes
        "cols": ["1", "2", "3", "4", "5"],
        "nodes": {
            "p": node(0, 0, "Profile", "robot as data", href="#step-profile",
                      code="tests/fixtures/toy_robot/profile/toy.yaml#L1-L3"),
            "b": node(1, 0, "Backend", "engine adapter", href="#step-backend",
                      code="tests/conformance/factories_symbolic.py#L1-L20"),
            "c": node(2, 0, "Conformance", "one entry", href="#step-conformance",
                      code="tests/conformance/conftest.py#L18-L28"),
            "m": node(3, 0, "Makefile", "variables +\ninclude", "new", href="#step-makefile",
                      code="tests/fixtures/toy_robot/Makefile#L1-L16"),
            "t": node(4, 0, "Checks", "profile, ports,\nmake -n", href="#step-checks"),
        },
        "edges": [["p", "b", "joints"], ["b", "c", "tested"], ["c", "m", "wired"], ["m", "t", "run"]],
    },
}


def figure_html(name):
    """The <figure> block of one diagram: inline SVG in a scrolling figure."""
    svg = fd.render(FIGS[name] | {"code_base": BASE}, name)
    return f'<figure class="fd-fig" markdown="0">{svg}</figure>'


def inject():
    """Replace every <!--fig:NAME-->...<!--/fig--> in the pages; return the ids it found."""
    pattern = re.compile(r"<!--fig:(\w+)-->.*?<!--/fig-->", re.S)
    for page in sorted(DOCS.glob("*.md")):
        text = page.read_text()
        new = pattern.sub(lambda m: f"<!--fig:{m.group(1)}-->{figure_html(m.group(1))}<!--/fig-->", text)
        if new != text:
            page.write_text(new)


def check_code():
    """Code links of every figure against this checkout."""
    problems = []
    for name, spec in FIGS.items():
        problems += [f"{name}: {p}" for p in fd.check_code_links(spec, ROOT)]
    return problems


def check_anchors(site_dir):
    """Per built page: href=#id links without an id (page-local) in the built html."""
    problems = []
    for html in Path(site_dir).rglob("index.html"):
        text = html.read_text()
        problems += [f"{html}: {a}" for a in fd.missing_anchors(text)]
    return problems


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--check-built":
        print("anchors:", check_anchors(sys.argv[2]) or "none missing")
    else:
        inject()
        print("code links:", check_code() or "none broken")
