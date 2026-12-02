# Two robots, one interface (demo video)

`two_robots_demo.py` controls two simulated robots IN PARALLEL through the same robot_body calls
(`set_joint_targets`, `step`, `joint_state`). Robot names and paths live in `two_robots.json`; the library
package stays free of them (`tests/test_lint.py` scans only `robot_body/`).

## How the parallelism works
- One controller process, two worker processes (`multiprocessing`, `spawn`). Each worker owns ONE `MuJoCoBackend`
  (its own model + `RobotProfile`).
- Every tick the controller sends the same tick (`index, t, dt`) to both workers before waiting for either answer;
  both step at the same time; each answers with `joint_state` and a free-camera frame. Frames are matched by tick
  (= simulated time) and composed side by side. The script prints each worker's wall-clock interval and the overlap.
- The motion is only `set_joint_targets` + `step` (lift, head pan and nod, arms to a ready pose, wave).
  Limits are clipped by the backend from each profile.

## Rerun
The two models need only `mujoco` 3.17 + EGL + numpy + cv2; the aiworker sim container has them and sees every repo
under `/aiworker_parent` (read-only; the script writes only under `/tmp`). The demo files must be on that mount.
1. `docker exec -e MUJOCO_GL=egl aiworker_sim_humble python3 -B /aiworker_parent/robot_body_wt_demo-two-robots/docs/demo/two_robots_demo.py --out /tmp/two_frames`
2. `docker cp aiworker_sim_humble:/tmp/two_frames ./frames`
3. Encode (no ffmpeg on the host: `pip install imageio-ffmpeg` in a venv gives a binary):
   `ffmpeg -framerate 30 -i frames/frame_%05d.png -c:v libx264 -pix_fmt yuv420p -crf 20 two_robots.mp4`

`--every N` renders only every Nth frame (quick preview). Model assets: the aiworker model comes from
`aiworker_robot/sim/third_party/robotis_mujoco_menagerie` (pinned in `sim/assets.lock`); the kcare model has no
floor or sky, so the script writes a copy with a floor, a light and a sky under `/tmp` (the original is untouched).

## Notes
- The free camera needs the engine objects, so the script reads `backend._model` / `backend._data` (private).
- The backend runs whole 0.002 s physics steps: one 1/30 s tick is 17 steps = 0.034 s, so 360 frames are 12.24 s
  of simulated time shown as 12 s of video.
- `lift`: the same distance (0.30 m) on both; the direction follows each robot's range (kcare goes up from 0.17 m,
  the aiworker lift has its home at the top of its range 0..-0.5 m, so it goes down).
- Gripper joints are not commanded. Poses are chosen by eye, not from a planner.
