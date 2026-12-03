"""Damped least squares inside joint limits. Plain numbers in and out; numpy loads on first use.

The problem is given as `evaluate(q) -> (error, jacobian)`, with error = wanted - current, so
the loop knows nothing about the engine. Damping falls while the error shrinks and rises when a
step fails (Levenberg-Marquardt), so singular poses slow the loop instead of throwing it.
"""
MAX_ITERATIONS = 200  # a reachable pose near the start needs a handful
FIRST_DAMPING = 1e-2  # added to J*J^T at the first step
MIN_DAMPING, MAX_DAMPING = 1e-8, 1e4  # beyond the top no step helps any more: stop
MAX_STEP = 0.3  # largest change of one joint in one iteration (rad or m)
AT_LIMIT = 1e-9  # this close to a bound a joint counts as sitting on it


def _numpy():
    """Import numpy on first use (it comes with the engine)."""
    import numpy  # noqa: PLC0415  (lazy: the base package must import without it)
    return numpy


def _step(np, jacobian, error, q, lower, upper, damping):
    """One damped step; joints that would push past a bound they sit on are left out."""
    free = np.ones(len(q), dtype=bool)
    step = np.zeros(len(q))
    while free.any():
        part = jacobian[:, free]
        system = part @ part.T + damping * np.eye(len(error))  # always invertible
        step[:] = 0.0
        step[free] = part.T @ np.linalg.solve(system, error)
        stuck = free & (((q <= lower + AT_LIMIT) & (step < 0))
                        | ((q >= upper - AT_LIMIT) & (step > 0)))
        if not stuck.any():  # every free joint may move as asked
            break
        free &= ~stuck  # solve again: the other joints take over
        step[stuck] = 0.0
    largest = float(np.abs(step).max())
    return step * (MAX_STEP / largest) if largest > MAX_STEP else step  # keep the direction


def damped_least_squares(evaluate, q0, lower, upper, is_close):
    """(q, error): from q0, walk towards error 0 until is_close(error) or no step improves.

    q always stays inside [lower, upper]; the caller judges the returned error."""
    np = _numpy()
    q = np.clip(q0, lower, upper)
    error, jacobian = evaluate(q)
    damping = FIRST_DAMPING
    for _ in range(MAX_ITERATIONS):
        if is_close(error) or damping > MAX_DAMPING:  # done, or stuck
            break
        trial = np.clip(q + _step(np, jacobian, error, q, lower, upper, damping), lower, upper)
        trial_error, trial_jacobian = evaluate(trial)
        if np.linalg.norm(trial_error) < np.linalg.norm(error):  # keep it and trust more
            q, error, jacobian = trial, trial_error, trial_jacobian
            damping = max(damping * 0.3, MIN_DAMPING)
        else:  # worse: take a shorter, safer step
            damping *= 5.0
    return q, error
