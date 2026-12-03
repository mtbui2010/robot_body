"""Terminate by port: stop a listener only with OUR marker and launch token. Linux (/proc) only."""
import argparse
import grp
import os
import pwd
import re
import secrets
import shlex
import shutil
import signal
import subprocess
import sys
import time

LAUNCH_KEY = "ROBOT_BODY_LAUNCH"  # env name of the per-launch secret handed to the sim
REGROUPED_KEY = "ROBOT_BODY_REGROUPED"  # set on the rerun, so it happens only once


def may_terminate(cmdline, marker, token=None):
    """Pure decision: True only if `marker` is exactly one element of `cmdline`.
    `cmdline` is argv followed by env entries (KEY=value); a marker may be either form.
    With a `token`, the entry `ROBOT_BODY_LAUNCH=<token>` must be there too: a foreign process that
    merely inherited the marker (or got it as an argument) does not know the per-launch secret.
    Anything empty, unknown or not a list of str gives False."""
    if not isinstance(marker, str) or not marker:  # no marker: nothing is ours
        return False
    if not isinstance(cmdline, (list, tuple)) or not cmdline:  # a bare string would match by char
        return False
    if not all(isinstance(item, str) for item in cmdline):
        return False
    if token is not None:  # a token was asked for: it must be a real secret and present
        if not isinstance(token, str) or not token or (LAUNCH_KEY + "=" + token) not in cmdline:
            return False
    return marker in cmdline  # exact element, never a substring


def read_token(path):
    """The token stored in `path`, or None when the file is missing, unreadable or empty."""
    try:
        with open(path, encoding="ascii") as handle:
            return handle.read().strip() or None  # an empty file is no token
    except OSError:  # missing or not readable: nothing can be ours
        return None


def write_new_token(path):
    """Write a fresh random token (owner-only file) and return it; one per launch."""
    token = secrets.token_hex(16)  # 128 random bits: a foreign process cannot guess it
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)  # the run folder may be new
    flags = os.O_WRONLY | os.O_CREAT | os.O_TRUNC
    descriptor = os.open(path, flags, 0o600)  # private from the first byte
    with os.fdopen(descriptor, "w", encoding="ascii") as handle:  # closes the descriptor too
        handle.write(token + "\n")
    return token


def _listening_uids(port):
    """The uids that own the listening sockets of `port` (/proc/net/tcp*, readable by anyone)."""
    uids = set()
    for name in ("/proc/net/tcp", "/proc/net/tcp6"):  # IPv4 table, then IPv6 table
        try:
            with open(name, encoding="ascii") as handle:
                rows = handle.read().splitlines()[1:]  # first row is the header
        except OSError:  # table missing (no such family)
            continue
        for row in rows:  # columns: local address (1), state (3), uid (7)
            fields = row.split()
            if int(fields[1].rsplit(":", 1)[1], 16) == port and fields[3] == "0A":
                uids.add(int(fields[7]))
    return uids


def _hidden_hint(port):
    """Why the holder is unreadable and what to do: whose socket it is, how to look and stop."""
    owners = ", ".join("uid %d" % uid for uid in sorted(_listening_uids(port))) or "unknown"
    return ("  the socket belongs to %s, you are uid %d (another user, or a container that runs "
            "as another uid)\n"
            "  look: sudo ss -ltnp 'sport = :%d'   then stop it: sudo kill <pid>"
            % (owners, os.getuid(), port))


def _listening_inodes(port):
    """Socket inodes listening on TCP `port` (IPv4 and IPv6) from /proc/net/tcp*."""
    inodes = set()  # one socket may be listed once per address family
    for name in ("/proc/net/tcp", "/proc/net/tcp6"):  # IPv4 table, then IPv6 table
        try:
            with open(name, encoding="ascii") as handle:
                rows = handle.read().splitlines()[1:]  # first row is the header
        except OSError:  # table missing (no such family)
            continue
        for row in rows:  # columns: local address, remote, state, ..., inode (field 9)
            fields = row.split()
            local_port = int(fields[1].rsplit(":", 1)[1], 16)  # hex port after the colon
            if local_port == port and fields[3] == "0A":  # state 0A = LISTEN
                inodes.add(fields[9])
    return inodes


def _read_nul_list(path):
    """Entries of a NUL separated /proc file; [] when unreadable (other user, gone)."""
    try:
        with open(path, "rb") as handle:  # bytes: the content is not always valid text
            return [part.decode("utf-8", "replace") for part in handle.read().split(b"\0") if part]
    except OSError:  # a process of another user (or root) hides its entries
        return []


def process_argv(pid):
    """The command line of a process as a list; [] when unreadable (other user, gone)."""
    return _read_nul_list("/proc/%d/cmdline" % pid)


def process_environ(pid):
    """The KEY=value entries of a process; [] when unreadable (other user, gone)."""
    return _read_nul_list("/proc/%d/environ" % pid)


def _fd_links(pid):
    """What each open file of `pid` points to; an fd that closes meanwhile is skipped alone."""
    fd_dir = "/proc/%d/fd" % pid  # the open files of this process
    try:
        names = os.listdir(fd_dir)
    except OSError:  # not ours to read, or exited meanwhile
        return []
    links = []
    for name in names:
        try:
            links.append(os.readlink(fd_dir + "/" + name))
        except OSError:  # this one closed (the listing's own fd, for the current process)
            continue
    return links


def listener_pids(port):
    """(pids, taken): the readable processes that hold a listening socket on `port`, in pid order,
    and whether anything listens at all (a listener whose owner is hidden gives ([], True))."""
    inodes = {"socket:[%s]" % inode for inode in _listening_inodes(port)}  # how /proc names them
    if not inodes:  # nobody listens: the port is free
        return [], False
    holders = []
    for pid in sorted(int(p) for p in os.listdir("/proc") if p.isdigit()):  # stable order
        if inodes.intersection(_fd_links(pid)):  # this process holds the listening socket
            holders.append(pid)
    return holders, True


def lookup_listener(port):
    """(pid, argv + env entries) of the listener on `port`; None when nothing listens;
    (None, []) when something listens but its owner cannot be read (other user, root, a proxy)."""
    pids, taken = listener_pids(port)
    if not taken:  # the port is free
        return None
    if not pids:  # the port is taken but the owner is hidden: the caller must not say "free"
        return None, []
    return pids[0], process_argv(pids[0]) + process_environ(pids[0])  # argv, then env entries


def terminate_by_port(port, marker, dry_run=False, lookup=lookup_listener, token=None,
                      kill=os.kill):
    """Stop the listener on `port` if it is ours; returns a one-line report."""
    found = lookup(port)  # injected in tests; /proc in real use
    if found is None:  # a free port: nothing to stop, and not an error
        return "nothing listening"
    pid, cmdline = found
    if pid is None:  # taken, but we cannot see who holds it: never "free", never "ours"
        return "unknown owner: port %d is taken by a process this user cannot read" % port
    if not may_terminate(cmdline, marker, token):  # foreign process: leave it alone
        what = marker if token is None else marker + " and the launch token"
        return "refused: pid %d on port %d does not carry %s" % (pid, port, what)
    if dry_run:  # report only: used by tests and by a cautious first look
        return "would stop pid %d on port %d" % (pid, port)
    try:
        kill(pid, signal.SIGTERM)  # polite stop; the caller waits and checks
    except OSError as err:  # not permitted, or it exited meanwhile
        return "refused: cannot stop pid %d on port %d (%s)" % (pid, port, err)
    return "stopped pid %d on port %d" % (pid, port)


def _describe(pid):
    """`pid N: command line`, shortened to keep one line per listener readable."""
    text = " ".join(" ".join(process_argv(pid)).split()) or "(command line unreadable)"  # one line
    return "pid %d: %s" % (pid, text if len(text) <= 80 else text[:77] + "...")


def _wait_until_free(port, grace):
    """Poll until nothing listens on `port` or `grace` seconds passed; True when it is free."""
    end = time.monotonic() + grace
    while _listening_inodes(port):  # still a listener
        if time.monotonic() >= end:
            return False
        time.sleep(0.05)
    return True


def _signal_all(pids, sig, port):
    """Send `sig` to each pid; returns one message per pid that could not be signalled."""
    failed = []
    for pid in pids:
        try:
            os.kill(pid, sig)
        except ProcessLookupError:  # exited meanwhile: that is what we wanted
            continue
        except OSError as err:  # not ours to signal (other user, root): no sudo, no fallback
            failed.append("cannot signal pid %d on port %d (%s)" % (pid, port, err))
    return failed


def _user_of(pid):
    """Name of the user that owns `pid` (the uid number when it has no name); '?' if unreadable."""
    try:
        uid = os.stat("/proc/%d" % pid).st_uid  # the owner of the /proc entry is the process user
    except OSError:  # exited meanwhile
        return "?"
    try:
        return pwd.getpwuid(uid).pw_name
    except KeyError:  # a uid without a passwd entry (for example inside a container)
        return str(uid)


def _comm_of(pid):
    """The short process name (comm) of `pid`; '?' if unreadable."""
    try:
        with open("/proc/%d/comm" % pid, encoding="utf-8", errors="replace") as handle:
            return handle.read().strip() or "?"
    except OSError:  # exited meanwhile
        return "?"


def _docker_names():
    """{full container id: name} from `docker ps`; {} when docker is absent, slow or failing."""
    try:
        done = subprocess.run(["docker", "ps", "--no-trunc", "--format", "{{.ID}} {{.Names}}"],
                              capture_output=True, text=True, timeout=3)
    except (OSError, subprocess.SubprocessError):  # no docker, no daemon access, or too slow
        return {}
    if done.returncode != 0:
        return {}
    pairs = (line.split(None, 1) for line in done.stdout.splitlines() if line.strip())
    return {fields[0]: fields[1] for fields in pairs if len(fields) == 2}


def container_of(pid, cgroup_file=None):
    """The docker container name of `pid` (the 12-char id if docker cannot name it); None when
    the cgroup shows no docker container. `cgroup_file` replaces /proc/<pid>/cgroup in tests."""
    path = cgroup_file or "/proc/%d/cgroup" % pid
    try:
        with open(path, encoding="utf-8", errors="replace") as handle:
            text = handle.read()
    except OSError:  # a process of another user or one that exited
        return None
    found = re.search(r"docker[-/]([0-9a-f]{64})", text)  # docker/<id> or docker-<id>.scope
    if not found:
        return None
    container_id = found.group(1)
    return _docker_names().get(container_id) or container_id[:12]  # best effort name


def describe_listener(port, pid, cgroup_file=None):
    """One block for the person: port, pid, user, process name, short command, container."""
    command = " ".join(" ".join(process_argv(pid)).split()) or "(command line unreadable)"
    if len(command) > 100:
        command = command[:97] + "..."
    lines = ["port %d: pid %d user %s process %s" % (port, pid, _user_of(pid), _comm_of(pid)),
             "  command: " + command]
    container = container_of(pid, cgroup_file)
    if container:
        lines.append("  container: " + container)
    return "\n".join(lines)


def _wants_yes(flag):
    """True when --yes was given or the environment has YES=1/true."""
    return flag or os.environ.get("YES", "").strip().lower() in ("1", "true")


def guard_by_port(port, grace=5.0, yes=False):
    """The run guard: describe whoever holds `port`, then stop it only after an explicit yes.
    0 = free or stopped, 1 = no tty and no yes (nothing killed), 4 = the person cancelled."""
    pids, taken = listener_pids(port)
    if not taken:  # nothing there: the run just continues, silently
        return 0
    for pid in pids:
        print(describe_listener(port, pid))
    if not pids:  # held by a process we cannot read: say so, never kill
        print("port %d is held by a process this user cannot read" % port)
        print(_hidden_hint(port))
        return 3
    if not _wants_yes(yes):
        if not (sys.stdin.isatty() and sys.stderr.isatty()):  # nobody to ask: never kill
            print("to stop it: make terminate %d  (or YES=1 to stop without asking)" % port)
            return 1
        sys.stderr.write("stop it and continue? [s/y = stop, Enter = cancel] ")
        sys.stderr.flush()
        if sys.stdin.readline().strip().lower() not in ("s", "y"):
            print("cancelled by the user")
            return 4
    return kill_by_port(port, grace)


def kill_by_port(port, grace=5.0, dry_run=False):
    """Stop whatever listens on TCP `port` (no marker check: the owner's explicit rule).
    SIGTERM, wait up to `grace` seconds, then SIGKILL the survivors. Prints what it does;
    returns 0 = nothing left listening, 1 = a listener survived or could not be signalled,
    3 = a listener whose owner cannot be read."""
    pids, taken = listener_pids(port)  # the readable holders, and whether anything listens
    if not taken:  # a free port is not an error
        print("nothing listening on port %d" % port)
        return 0
    if not pids:  # taken, but nobody readable holds it: cannot signal what we cannot see
        print("unknown owner: port %d is taken by a process this user cannot read" % port)
        print(_hidden_hint(port))
        return 3
    for pid in pids:
        print("listener on port %d: %s" % (port, _describe(pid)))
    if dry_run:  # report only: nothing is sent
        print("would send SIGTERM, then SIGKILL after %gs, to pids %s" % (grace, pids))
        return 0
    problems = _signal_all(pids, signal.SIGTERM, port)  # polite stop first
    if not _wait_until_free(port, grace):  # some listener ignored SIGTERM
        survivors = listener_pids(port)[0]
        print("still listening after %gs: SIGKILL to pids %s" % (grace, survivors))
        problems += _signal_all(survivors, signal.SIGKILL, port)
        _wait_until_free(port, 2.0)  # SIGKILL is not instant: give the kernel a moment
    for problem in problems:
        print(problem)
    if _listening_inodes(port):  # something is still there
        print("port %d is still in use" % port)
        return 1
    print("port %d is free" % port)
    return 0


def _login_group():
    """(gid, name) of the user's own primary group, as the user database says it."""
    gid = pwd.getpwuid(os.getuid()).pw_gid
    return gid, grp.getgrgid(gid).gr_name


def _rerun_as_login_group(port, argv):
    """Linux shows /proc/<pid>/fd only when uid AND gid match, so a shell under `newgrp docker`
    cannot see the user's own listeners. When that is the case, run this tool again under the
    user's login group (`sg`, no password for one's own group). None = no rerun is needed."""
    if os.environ.get(REGROUPED_KEY):  # already rerun: never loop
        return None
    pids, taken = listener_pids(port)
    if pids or not taken:  # readable, or free: nothing to work around
        return None
    try:
        gid, name = _login_group()
    except KeyError:  # no name for the user or group: keep the plain report
        return None
    if os.getegid() == gid or not shutil.which("sg"):  # same group: truly another user
        return None
    module = [sys.executable, "-m", "robot_body.ports.owner"]
    command = shlex.join(module + list(argv))
    print("port %d: this shell's group cannot read the holder; retrying as group %s"
          % (port, name),
          flush=True)
    env = dict(os.environ, **{REGROUPED_KEY: "1"})  # tells the rerun not to rerun again
    return subprocess.call(["sg", name, "-c", command], env=env)


def _terminate_command(args):
    """`terminate`: print the report; 1 = refused, 3 = port taken by an unreadable owner."""
    token = None
    if args.token_file:  # a missing or empty file means no process can be ours
        token = read_token(args.token_file) or ""
    report = terminate_by_port(args.port, args.marker, args.dry_run, token=token)
    print(report)  # the one-line report is what make shows
    if report.startswith("unknown owner"):
        print(_hidden_hint(args.port))
        return 3  # distinct, so make stops before it starts into a port clash
    return 1 if report.startswith("refused") else 0  # a refusal is visible to make


def main(argv=None):
    """Entry used by mk/sim_ctl.mk: `terminate --port N --marker M [--token-file F] [--dry-run]`,
    or `kill --port N [--grace S] [--dry-run] [--ask [--yes]]` (any listener),
    or `newtoken --file F` (prints nothing; the token goes to the file only)."""
    # two actions share one parser; each checks its own required options below
    parser = argparse.ArgumentParser(prog="python -m robot_body.ports.owner")
    parser.add_argument("action", choices=["terminate", "newtoken", "kill"])
    parser.add_argument("--port", type=int)
    parser.add_argument("--marker")
    parser.add_argument("--token-file")
    parser.add_argument("--file")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--grace", type=float, default=5.0)  # seconds before SIGKILL (kill only)
    parser.add_argument("--ask", action="store_true")  # kill only: the run guard
    parser.add_argument("--yes", action="store_true")  # with --ask: stop without asking
    argv = sys.argv[1:] if argv is None else list(argv)
    args = parser.parse_args(argv)
    if args.action != "newtoken" and args.port is not None:  # the port actions read /proc
        rerun = _rerun_as_login_group(args.port, argv)
        if rerun is not None:
            return rerun
    if args.action == "kill":  # any listener, no marker: what `make terminate PORT=n` runs
        if args.port is None:
            parser.error("kill needs --port")
        if args.ask:  # describe the holder, ask, never kill without a yes
            return guard_by_port(args.port, args.grace, args.yes)
        return kill_by_port(args.port, args.grace, args.dry_run)
    if args.action == "newtoken":  # the token goes to the file only, never to the terminal
        if not args.file:
            parser.error("newtoken needs --file")
        write_new_token(args.file)
        return 0
    if args.port is None or not args.marker:
        parser.error("terminate needs --port and --marker")
    return _terminate_command(args)


if __name__ == "__main__":
    sys.exit(main())
