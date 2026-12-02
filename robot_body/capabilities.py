"""The one capability vocabulary: what a backend declares and a profile may ask of it."""

# camera: frames; physics: a simulated clock and dynamics; skills / symbolic_state: the symbolic
# world; realtime_clock: time follows the wall clock (the real robot).
KNOWN_CAPABILITIES = frozenset({"camera", "physics", "skills", "symbolic_state", "realtime_clock"})
