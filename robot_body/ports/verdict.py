"""The last word of `make run`: RUNNING (checked), FINISHED (a one-shot) or FAILED (and why).

mk/run_verdict.mk runs the repo's real `make run` under this module. The inner make writes a spec
(key=value lines) to $ROBOT_RUN_SPEC: robot, mode, api, also*, note, line*, check*, log, stop,
timeout, and for a server that stays in the foreground start/after (output markers).
A check is `http URL`, `tcp HOST PORT` or `probe CMD` (bash; exit 0 ready, 3 finished,
2 failed with the reason as its last line, anything else: not yet).
"""
import argparse
import os
import re
import signal
import socket
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

from robot_body.ports.relay import Relay

REPEATED = ("check", "also", "line")  # keys that may appear more than once
DEFAULT_TIMEOUT = 60.0  # seconds to wait for the ports after the start commands returned
FOREGROUND_GONE_TIMEOUT = 5.0  # the same, when the command of a foreground server has returned
FAILURE_WORDS = re.compile(r"failed|refused|not started|not ready|missing|no container|in use|"
                           r"held by|\*\*\*|error|exited|did not", re.IGNORECASE)
NOISE = re.compile(r"^make(\[\d+\])?: (\*\*\* \[|Entering|Leaving)")  # make's own bookkeeping
ANSI = re.compile(r"\x1b\[[0-9;?]*[a-zA-Z]")  # colour codes of a terminal


def parse_spec(text):
    """The spec lines as a dict; repeated keys become lists, empty values are dropped."""
    spec = {key: [] for key in REPEATED}  # every repeated key exists
    # one key=value per line
    for line in text.splitlines():
        key, sep, value = line.partition("=")  # split at the first `=` only
        key, value = key.strip(), value.strip()
        if not sep or not value:  # blank line or unset value
            continue
        if key in REPEATED:  # collect or set
            spec[key].append(value)
        else:
            spec[key] = value
    return spec


def read_spec(path):
    """The spec the inner make wrote (empty when it stopped before writing one)."""
    try:
        with open(path, encoding="utf-8") as handle:  # missing when make stopped early
            return parse_spec(handle.read())
    except OSError:
        return parse_spec("")


def _check_http(url):
    """Any HTTP answer below 500 means a server is there."""
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))  # local: no proxy
    try:
        opener.open(url, timeout=3).close()  # success status
    except urllib.error.HTTPError as err:
        return ("ready" if err.code < 500 else "waiting"), "HTTP %d" % err.code
    except (OSError, ValueError) as err:  # refused, timed out, bad answer
        return "waiting", str(err)
    return "ready", ""


def _check_tcp(host, port):
    """A TCP connect succeeds."""
    try:
        socket.create_connection((host, int(port)), timeout=3).close()  # only the handshake
    except OSError as err:
        return "waiting", str(err)
    return "ready", ""


def _check_probe(command):
    """The repo's own question, answered by the exit code."""
    try:
        # bounded: a hung `docker exec` must not hang the verdict
        done = subprocess.run(["bash", "-c", command], capture_output=True, text=True, timeout=20)
    except subprocess.TimeoutExpired:
        return "waiting", "probe timed out"
    lines = (done.stdout + done.stderr).strip().splitlines()  # the last line is the reason
    state = {0: "ready", 2: "failed", 3: "finished"}.get(done.returncode, "waiting")
    return state, lines[-1] if lines else ""


def check_once(check):
    """(state, detail) of one check line; state: ready, finished, failed or waiting."""
    kind, _, rest = check.partition(" ")  # `kind arguments`
    # dispatch by kind
    if kind == "http":
        return _check_http(rest)
    if kind == "tcp":
        return _check_tcp(*rest.split())
    if kind == "probe":
        return _check_probe(rest)
    return "failed", "unknown check: " + check  # a typo in a repo spec


def _check_all(checks):
    """(state, detail) of all checks together."""
    finished = False  # any one-shot done?
    # the first problem decides
    for check in checks:
        state, detail = check_once(check)
        if state == "failed":
            return state, detail or check
        if state == "waiting":  # name the check that is still missing
            what = "a probe" if check.startswith("probe ") else check
            return state, "%s: %s" % (what, detail or "no answer")
        finished = finished or state == "finished"
    return ("finished" if finished else "ready"), ""


def wait_ready(checks, timeout, stopped=lambda: False):
    """Poll until every check is ready, one fails, `timeout` seconds passed or `stopped()`."""
    if not checks:  # never claim what was not checked
        return "failed", "this mode declares nothing to check"
    end = time.monotonic() + timeout  # the bounded wait
    while True:
        state, detail = _check_all(checks)
        if stopped():  # Ctrl-C must not wait for the timeout
            return "failed", "stopped by the user"
        if state != "waiting":
            return state, detail
        if time.monotonic() >= end:
            return "failed", "not ready after %gs (%s)" % (timeout, detail)
        time.sleep(0.5)


def failure_reason(output, code):
    """The most telling line of the output of a failed run."""
    # progress bars use \r
    lines = [ANSI.sub("", line).strip() for line in output.replace("\r", "\n").splitlines()]
    lines = [line for line in lines if line and not NOISE.match(line)]
    # the user's own decision wins (a terminal puts it on the same line as the question)
    if any("cancelled by the user" in line for line in lines):
        return "cancelled by the user"
    telling = [line for line in lines if FAILURE_WORDS.search(line)] or lines
    return telling[-1][:240] if telling else "make run ended with exit %d" % code


def verdict_line(word, robot, mode, spec, run_log):
    """`RUNNING robot mode: API ..., ..., log ..., stop: ...`."""
    parts = ["API " + spec["api"]] if spec.get("api") else []  # the API first
    # then the other ports
    parts += spec["also"]
    if spec.get("note"):
        parts.append(spec["note"])
    parts.append("log " + spec.get("log", run_log))  # the server log, else the run log
    if spec.get("stop"):
        parts.append("stop: " + spec["stop"])
    return "%s %s %s: %s" % (word, robot, mode, ", ".join(parts))


class Run:
    """One `make run`: start it, watch it, and say how it ended."""

    def __init__(self, args):
        self.args = args
        # where the inner make writes
        handle, self.spec_path = tempfile.mkstemp(prefix="robot-run-", suffix=".spec")
        os.close(handle)
        self.relay = None
        self.interrupted = False

    # read again each time: the inner make writes it late
    def spec(self):
        return read_spec(self.spec_path)

    def say(self, line):
        """Print a line of our own on the screen and in the run log."""
        try:  # neither a lost screen nor an unwritable log may end the watch
            print(line, flush=True)
            with open(self.args.log, "a", encoding="utf-8") as handle:
                handle.write(line + "\n")
        except OSError:
            return

    def timeout(self, spec):  # environment, then the spec, then the default
        return float(os.environ.get("RUN_VERDICT_TIMEOUT") or spec.get("timeout")
                     or self.args.timeout)

    def good(self, word, spec):
        """Print the extra lines of the spec, then the RUNNING / FINISHED line."""
        for line in spec["line"]:  # such as a licence notice
            self.say(line)
        self.say(verdict_line(word, spec.get("robot", self.args.robot),
                              spec.get("mode", self.args.mode), spec, self.args.log))

    def failed(self, reason, spec, launched=False, extra=""):
        """Print the FAILED line."""
        # only a started server has a log worth reading
        server_log = spec.get("log") if launched else None
        self.say("FAILED %s %s: %s, log %s%s%s" % (
            spec.get("robot", self.args.robot), spec.get("mode", self.args.mode), reason,
            self.args.log, ", server log " + server_log if server_log else "", extra))

    def _stop_signal(self, number, _frame):
        """Ctrl-C reaches the child by itself; a SIGTERM to us is passed on."""
        # remembered for the verdict
        self.interrupted = True
        if number == signal.SIGTERM and self.relay:
            self.relay.process.terminate()

    def start(self):
        # unbuffered keeps the order of lines
        env = dict(os.environ, ROBOT_RUN_SPEC=self.spec_path, PYTHONUNBUFFERED="1")
        for number in (signal.SIGINT, signal.SIGTERM):
            signal.signal(number, self._stop_signal)
        self.relay = Relay(self.args.command, env, self.args.log)

    def watch(self):
        """Pass the output on until the command ends; announce a foreground server meanwhile.
        Returns "running" or "gave up" when a verdict was already printed, else None."""
        announced, deadline, next_check = None, None, 0.0  # foreground state
        # until make ends
        while self.relay.process.poll() is None:
            self.relay.pump(0.2)
            spec = self.spec()
            # only a foreground server is probed while the command runs
            if announced == "running" or "after" not in spec or time.monotonic() < next_check:
                continue
            next_check = time.monotonic() + 0.5
            # markers of the launch and of the open port
            self.relay.watch_for([spec["after"], spec.get("start", spec["after"])])
            if deadline is None and self.relay.seen:  # the server was launched
                deadline = time.monotonic() + self.timeout(spec)
            if spec["after"] in self.relay.seen and _check_all(spec["check"])[0] == "ready":
                self.good("RUNNING", spec)
                announced = "running"
            elif announced is None and deadline and time.monotonic() > deadline:
                self.failed("the server did not answer within %gs (its process is still running; "
                            "stop: %s)" % (self.timeout(spec), spec.get("stop", "Ctrl-C")), spec)
                announced = "gave up"
        return announced

    def finish(self, announced):
        """The verdict after the command ended; returns the exit code."""
        code, spec = self.relay.process.returncode, self.spec()  # how the command ended
        reason = failure_reason(self.relay.text(), code)
        # a stop on purpose is not a RUNNING either
        if self.interrupted:
            self.failed("stopped by the user (Ctrl-C or a signal)", spec)
            return code if code > 0 else 130
        if announced:  # a foreground server that has now ended
            self.failed("the server ended (exit %d): %s" % (code, reason), spec)
            return code if code > 0 else 1
        if code != 0:  # an earlier step or the start itself failed
            self.failed(reason, spec)
            return code if code > 0 else 1
        # the commands returned: now check what they claim
        timeout = self.timeout(spec)
        if "after" in spec:  # a foreground server that has returned has little left to wait for
            timeout = min(timeout, FOREGROUND_GONE_TIMEOUT)
        state, detail = wait_ready(spec["check"], timeout, lambda: self.interrupted)
        if self.interrupted:
            self.failed(detail or "stopped by the user", spec, launched=True)
            return 130
        if state == "failed":
            self.failed(detail, spec, launched=True)
            return 1
        self.good("RUNNING" if state == "ready" else "FINISHED", spec)
        return 0

    def run(self):
        try:
            self.start()
            # output passes through here
            announced = self.watch()
            self.relay.close()  # drain before judging the output
            return self.finish(announced)
        finally:
            os.unlink(self.spec_path)


def main(argv=None):
    """`python -m robot_body.ports.verdict --robot R --mode M --log FILE -- make ... run`."""
    parser = argparse.ArgumentParser(prog="python -m robot_body.ports.verdict")
    parser.add_argument("--robot", required=True)  # the labels used when make stops before its spec
    parser.add_argument("--mode", required=True)
    parser.add_argument("--log", required=True)
    parser.add_argument("--timeout", type=float, default=DEFAULT_TIMEOUT)
    parser.add_argument("command", nargs="+")  # the real make call, after `--`
    args = parser.parse_args(argv)
    args.log = os.path.abspath(args.log)
    return Run(args).run()


if __name__ == "__main__":
    sys.exit(main())
