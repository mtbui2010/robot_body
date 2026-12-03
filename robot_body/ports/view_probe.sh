#!/bin/bash
# view_probe.sh <pid file> <result json> <log>: is a viewer that listens on no port up?  (a probe of ports/verdict.py)
# Exit 0 = it runs with a window and wrote its result, 3 = it finished its steps, 2 = it failed (the reason is printed), 1 = not yet.
# Runs inside the sim container too: robot repos pass this text to `bash -c`, so it uses nothing but bash, grep and /proc.
pid_file=$1 result=$2 log=$3
pid=$(cat "$pid_file" 2>/dev/null)
last_line() { grep -v '^[[:space:]]*$' "$log" 2>/dev/null | tail -n 1; }
# alive: the process exists and is not a zombie
alive() { [ -n "$pid" ] && grep -qs '^State:[[:space:]]*[^Z[:space:]]' "/proc/$pid/status"; }
# written by THIS run (newer than the pid file) and holding the robot's joints: an early or old file does not count
has_result() { [ "$result" -nt "$pid_file" ] && grep -q '"joints"' "$result"; }

if [ "$result" -nt "$pid_file" ] && grep -q '"error"[[:space:]]*:' "$result"; then
    echo "the viewer reported $(grep -o '"error"[[:space:]]*:.*' "$result" | head -n 1)"; exit 2
fi
# the steps are done: a headless viewer ends by itself, so it is never called running
has_result && grep -q 'frames: done$' "$log" 2>/dev/null && exit 3
if alive; then
    # a viewer with a window (--gui) stays up: ready as soon as it has its result
    grep -qs -- '--gui' "/proc/$pid/cmdline" && has_result && exit 0
    echo "still working: $(last_line)"; exit 1
fi
echo "the viewer exited: $(last_line)"; exit 2
