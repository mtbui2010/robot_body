"""The loop that calls ServiceCore.tick: one physics tick at a time, state published at the profile
rate."""
import time

from .contract import state_hz


def run_loop(core, profile, dt=1.0 / 120.0, steps=0, should_stop=lambda: False,
             on_first_state=lambda: None, realtime=True, clock=time.monotonic, sleep=time.sleep):
    """Tick until should_stop() or `steps` ticks (0 = no limit); returns the ticks done.

    The state goes out at the profile's state_hz of WALL time (a fixed grid, no drift). With
    `realtime` the loop sleeps so simulated time follows the wall clock. Run it from the thread
    that owns the engine (Isaac: the thread of the app)."""
    period = 1.0 / state_hz(profile)  # the rate is read from the profile (ServiceError when absent)
    # wall-clock start, the next publish time on the grid, ticks done, states sent, sim seconds so
    # far
    start = clock()
    next_publish, done, published, simulated = 0.0, 0, 0, 0.0
    while not should_stop() and (steps == 0 or done < steps):
        elapsed = clock() - start
        due = elapsed >= next_publish  # time for a state message?
        simulated += core.tick(dt, publish=due)  # the engine may advance less than dt
        done += 1
        if due:
            # keep the grid; never schedule in the past
            next_publish = max(next_publish + period, elapsed)
            published += 1
            if published == 1:  # tell the caller the first state is out (a readiness signal)
                on_first_state()
        if realtime:
            lag = simulated - (clock() - start)  # ahead of the wall clock by this much
            if lag > 0:  # sleep off the difference
                sleep(lag)
    return done
