"""Demo: two simulated robots controlled IN PARALLEL through the same robot_body interface.

Each robot lives in its OWN worker process (multiprocessing, spawn) that owns one MuJoCoBackend (model +
RobotProfile from docs/demo/two_robots.json). One controller process sends the same command tick to both
workers at the same moment; each worker answers with set_joint_targets + step + joint_state + a free-camera
frame. The controller composes the two frames side by side (matched by simulated time) with captions.
Run inside a container that has python3, mujoco (EGL), numpy and cv2. See docs/demo/README.md.
"""
import argparse
import json
import math
import multiprocessing
import os
import sys
import time
from pathlib import Path

os.environ.setdefault("MUJOCO_GL", "egl")  # headless rendering; must be set before mujoco is imported

import cv2  # noqa: E402  (captions)
import numpy as np  # noqa: E402

REPO = Path(__file__).resolve().parents[2]  # the robot_body checkout this script lives in
sys.path.insert(0, str(REPO))  # robot_body is not installed in the container

import mujoco  # noqa: E402
from robot_body.backend.mujoco import MuJoCoBackend  # noqa: E402
from robot_body.profile import load_profile  # noqa: E402

FPS = 30
PANEL_W, PANEL_H = 640, 560  # one robot view
TOP_H, TITLE_H, BOTTOM_H = 50, 40, 70  # banner, panel titles, command bar: 50+40+560+70 = 720
LIFT_DELTA = 0.30  # metres the lift moves in the demo (direction follows each robot's own limits)
PAN_TARGET = 0.4  # head pan in rad
NOD_AMPLITUDE = 0.3  # head nod in rad around each robot's own centre
WAVE_HZ = 1.5  # wave frequency
# Timeline in seconds: (name, start, end)
PHASES = {"lift": (0.5, 3.5), "pan": (1.5, 3.5), "nod": (3.5, 6.5), "ready": (4.0, 6.5),
          "raise": (6.5, 7.0), "wave": (7.0, 11.5)}


def smooth(t, start, end):
    """0 before start, 1 after end, smooth in between."""
    x = min(max((t - start) / (end - start), 0.0), 1.0)
    return x * x * (3 - 2 * x)


def blend(a, b, w):
    """Linear blend from a to b by weight w."""
    return a + (b - a) * w


def prepare_model(cfg, root, tmp_dir):
    """Return the MJCF path to load; add a floor, light and sky when the model has none (written under tmp_dir)."""
    mjcf = root / cfg["mjcf"]
    if not cfg["add_floor"]:
        return mjcf
    spec = mujoco.MjSpec.from_file(str(mjcf))
    spec.meshdir = str(root / cfg["mjcf_dir_for_meshes"])  # meshes are found from the new file location
    tex = spec.add_texture(name="sky", type=mujoco.mjtTexture.mjTEXTURE_SKYBOX,
                           builtin=mujoco.mjtBuiltin.mjBUILTIN_GRADIENT, rgb1=[0.3, 0.5, 0.7],
                           rgb2=[0, 0, 0], width=512, height=3072)
    del tex
    spec.add_texture(name="ground", type=mujoco.mjtTexture.mjTEXTURE_2D, builtin=mujoco.mjtBuiltin.mjBUILTIN_CHECKER,
                     mark=mujoco.mjtMark.mjMARK_EDGE, rgb1=[0.2, 0.3, 0.4], rgb2=[0.1, 0.2, 0.3],
                     markrgb=[0.8, 0.8, 0.8], width=300, height=300)
    spec.add_material(name="ground", textures=["", "ground"], texuniform=True, texrepeat=[5, 5], reflectance=0.2)
    spec.worldbody.add_geom(name="demo_floor", type=mujoco.mjtGeom.mjGEOM_PLANE, size=[0, 0, 0.05], material="ground")
    spec.worldbody.add_light(pos=[0, 0, 2.5], dir=[0, 0, -1], type=mujoco.mjtLightType.mjLIGHT_DIRECTIONAL)
    out = tmp_dir / "scene_with_floor.xml"
    out.write_text(spec.to_xml())
    return out


class Robot:
    """One robot: its backend, its data and the motion it is asked to perform."""

    def __init__(self, cfg, root, tmp_dir):
        self.cfg = cfg
        self.profile = load_profile(str(root / cfg["profile"]))
        self.backend = MuJoCoBackend(with_camera=True)  # the profiles need "camera"; this demo films with a free camera
        self.backend.load_world(self.profile, str(prepare_model(cfg, root, tmp_dir)))
        self.home = {j.name: j.home.value for j in self.profile.joints}
        self.model, self.data = self.backend._model, self.backend._data  # engine objects for the free camera only
        self.model.vis.global_.offwidth, self.model.vis.global_.offheight = PANEL_W, PANEL_H  # framebuffer size
        self.renderer = mujoco.Renderer(self.model, PANEL_H, PANEL_W)
        self.camera = self._make_camera()

    def _make_camera(self):
        """A free camera that looks at the robot: centre and size come from the model statistics."""
        cam = mujoco.MjvCamera()
        spec = self.cfg["camera"]
        cam.type = mujoco.mjtCamera.mjCAMERA_FREE
        cam.lookat[:] = np.array(self.model.stat.center) + np.array(spec["lookat_offset"])
        cam.distance = self.model.stat.extent * spec["distance_x_extent"]
        cam.azimuth, cam.elevation = spec["azimuth"], spec["elevation"]
        return cam

    def targets_at(self, t):
        """The joint targets of this robot at demo time t (only joints that the demo moves)."""
        c, home = self.cfg, self.home
        out = {}
        lift = c["lift"]["joint"]  # lift by the same distance on every robot
        direction = 1.0 if c["lift"]["to"] > home[lift] else -1.0
        out[lift] = home[lift] + direction * LIFT_DELTA * smooth(t, *PHASES["lift"])
        out[c["head_pan"]["joint"]] = PAN_TARGET * smooth(t, *PHASES["pan"])
        nod = c["head_nod"]  # nod = sine around the centre, faded in and out
        envelope = smooth(t, 3.5, 3.9) * (1 - smooth(t, 6.1, 6.5))
        out[nod["joint"]] = blend(home[nod["joint"]], nod["center"], smooth(t, 3.0, 3.5)) \
            + NOD_AMPLITUDE * envelope * math.sin(2 * math.pi * (t - 3.5) / 1.5)
        ready = smooth(t, *PHASES["ready"])
        for joint, value in c["arms_ready"].items():
            out[joint] = blend(home[joint], value, ready)
        wave = c["wave"]  # arm-up pose first, then oscillate one wrist joint
        for joint, value in wave["extra"].items():
            out[joint] = blend(c["arms_ready"].get(joint, home[joint]), value, smooth(t, *PHASES["raise"]))
        base = c["arms_ready"].get(wave["joint"], home[wave["joint"]])
        swing = smooth(t, 7.0, 7.4) * (1 - smooth(t, 11.1, 11.5))
        out[wave["joint"]] = base + wave["amplitude"] * swing * math.sin(2 * math.pi * WAVE_HZ * (t - 7.0))
        return out

    def render(self):
        """One RGB frame (PANEL_H x PANEL_W x 3) from the free camera."""
        self.renderer.update_scene(self.data, camera=self.camera)
        return self.renderer.render().copy()


def command_text(t):
    """The caption of the command that is active at time t."""
    parts = []
    if t < PHASES["lift"][1]:
        parts.append(f"lift {LIFT_DELTA:.2f} m")
    if PHASES["pan"][0] <= t < PHASES["nod"][1]:
        parts.append(f"head {PAN_TARGET:+.1f} rad")
    if PHASES["nod"][0] <= t < PHASES["nod"][1]:
        parts.append("nod")
    if PHASES["ready"][0] <= t:
        parts.append("arms ready")
    if PHASES["wave"][0] <= t < PHASES["wave"][1] + 0.5:
        parts.append("wave")
    return "  ".join(parts) if parts else "start: home pose"


def put_text(img, text, x, y, scale=0.8, color=(255, 255, 255), center_in=None):
    """Draw text with a dark outline; center_in=(x0, x1) centres it inside that span."""
    font = cv2.FONT_HERSHEY_SIMPLEX
    if center_in:
        width = cv2.getTextSize(text, font, scale, 2)[0][0]
        x = (center_in[0] + center_in[1] - width) // 2
    cv2.putText(img, text, (x, y), font, scale, (0, 0, 0), 4, cv2.LINE_AA)
    cv2.putText(img, text, (x, y), font, scale, color, 2, cv2.LINE_AA)


def compose(frames, cfgs, t, total, lifts):
    """Side-by-side frame with banner, panel titles, live lift readings, command bar and progress bar."""
    width = PANEL_W * 2
    canvas = np.zeros((TOP_H + TITLE_H + PANEL_H + BOTTOM_H, width, 3), np.uint8)
    canvas[:] = (24, 24, 28)
    put_text(canvas, "robot_body: one interface, two robots", 0, 28, 0.9, (255, 255, 255), (0, width))
    put_text(canvas, "2 worker processes in parallel, same calls: set_joint_targets + step + joint_state",
             0, TOP_H - 3, 0.5, (190, 190, 190), (0, width))
    for i, (frame, cfg) in enumerate(zip(frames, cfgs)):
        x0 = i * PANEL_W
        put_text(canvas, cfg["title"], 0, TOP_H + 29, 0.85, (120, 220, 255), (x0, x0 + PANEL_W))
        canvas[TOP_H + TITLE_H:TOP_H + TITLE_H + PANEL_H, x0:x0 + PANEL_W] = frame
        put_text(canvas, f"{cfg['lift']['joint']} = {lifts[i]:+.2f} m", x0 + 12,
                 TOP_H + TITLE_H + PANEL_H - 12, 0.6, (255, 255, 120))
    cv2.line(canvas, (PANEL_W, TOP_H), (PANEL_W, TOP_H + TITLE_H + PANEL_H), (90, 90, 100), 2)
    y = TOP_H + TITLE_H + PANEL_H
    put_text(canvas, command_text(t), 0, y + 30, 0.9, (255, 255, 255), (0, width))
    bar_x0, bar_x1, bar_y = 40, width - 140, y + 52
    cv2.rectangle(canvas, (bar_x0, bar_y), (bar_x1, bar_y + 10), (70, 70, 80), -1)
    cv2.rectangle(canvas, (bar_x0, bar_y), (bar_x0 + int((bar_x1 - bar_x0) * t / total), bar_y + 10), (120, 220, 255), -1)
    put_text(canvas, f"{t:4.1f} / {total:.0f} s", bar_x1 + 15, bar_y + 12, 0.6)
    return canvas



def worker(cfg, root, tmp_dir, conn):
    """One process = one robot = one MuJoCoBackend. Obeys the controller's ticks and answers with its state."""
    robot = Robot(cfg, root, tmp_dir)  # the backend and its model live only in this process
    conn.send(("ready", os.getpid()))
    first = last = None
    while True:
        message = conn.recv()  # ("tick", index, t, dt, render) or ("stop",)
        if message[0] == "stop":
            break
        _, index, t, dt, render = message
        first = first or time.time()  # wall-clock start of this robot's run
        robot.backend.set_joint_targets(robot.targets_at(t))  # the same robot_body calls in every worker
        robot.backend.step(dt)
        reply = {"index": index, "sim_time": robot.backend.sim_time(), "joints": robot.backend.joint_state(),
                 "frame": robot.render() if render else None}
        last = time.time()  # wall-clock end of the latest step
        conn.send(reply)
    conn.send(("done", first, last, robot.backend.sim_time()))
    robot.backend.close()


def run(args):
    """Controller: start one worker process per robot, send the same tick to both at once, compose the frames."""
    root, out = Path(args.root), Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    cfgs = json.loads((Path(__file__).with_name("two_robots.json")).read_text())["robots"]
    tmp_dir = Path(args.tmp)
    tmp_dir.mkdir(parents=True, exist_ok=True)
    ctx = multiprocessing.get_context("spawn")  # fresh interpreters: no shared GL context or engine state
    pipes, procs = [], []
    for cfg in cfgs:
        parent_end, child_end = ctx.Pipe()
        proc = ctx.Process(target=worker, args=(cfg, root, tmp_dir, child_end))
        proc.start()
        pipes.append(parent_end)
        procs.append(proc)
    print("workers (pid):", [p.recv()[1] for p in pipes], "controller pid", os.getpid())
    dt, total = 1.0 / FPS, args.seconds
    for index in range(int(total * FPS)):
        t = index * dt
        render = not (args.every and index % args.every)  # preview mode renders fewer frames
        for pipe in pipes:  # the same command tick goes to both robots before either answer is awaited
            pipe.send(("tick", index, t, dt, render))
        replies = [pipe.recv() for pipe in pipes]
        if render:
            lifts = [r["joints"][cfg["lift"]["joint"]] for r, cfg in zip(replies, cfgs)]
            image = compose([r["frame"] for r in replies], cfgs, t, total, lifts)
            cv2.imwrite(str(out / f"frame_{index:05d}.png"), cv2.cvtColor(image, cv2.COLOR_RGB2BGR))
    intervals = []
    for pipe in pipes:
        pipe.send(("stop",))
        _, first, last, sim_time = pipe.recv()
        intervals.append((first, last, sim_time))
    for proc in procs:
        proc.join()
    overlap = min(i[1] for i in intervals) - max(i[0] for i in intervals)
    for cfg, (first, last, sim_time) in zip(cfgs, intervals):
        print(f"{cfg['title']}: wall {first:.3f} -> {last:.3f} ({last - first:.2f} s), sim time {sim_time:.2f} s")
    print(f"wall-clock overlap of the two robots' runs: {overlap:.2f} s "
          f"of {max(i[1] for i in intervals) - min(i[0] for i in intervals):.2f} s total")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", default="/aiworker_parent", help="folder that holds all the repos")
    parser.add_argument("--out", default="/tmp/two_robots_frames", help="folder for the PNG frames")
    parser.add_argument("--tmp", default="/tmp/two_robots_scene", help="folder for the generated scene file")
    parser.add_argument("--seconds", type=float, default=12.0)
    parser.add_argument("--every", type=int, default=0, help="render only every Nth frame (preview)")
    run(parser.parse_args())
