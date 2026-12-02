"""Terminate by port: stop a listener only when it carries OUR marker. Linux (/proc) only."""
import argparse
import os
import signal
import sys


def may_terminate(cmdline, marker):
    """Pure decision: True only if `marker` is exactly one element of `cmdline`.
    `cmdline` is argv followed by env entries (KEY=value); a marker may be either form.
    Anything empty, unknown or not a list of str gives False."""
    if not isinstance(marker, str) or not marker:  # no marker: nothing is ours
        return False
    if not isinstance(cmdline, (list, tuple)) or not cmdline:  # a bare string would match by char
        return False
    if not all(isinstance(item, str) for item in cmdline):
        return False
    return marker in cmdline  # exact element, never a substring


def _listening_inodes(port):
    """Socket inodes listening on TCP `port` (IPv4 and IPv6) from /proc/net/tcp*."""
    inodes = set()
    for name in ("/proc/net/tcp", "/proc/net/tcp6"):
        try:
            with open(name, encoding="ascii") as handle:
                rows = handle.read().splitlines()[1:]  # first row is the header
        except OSError:  # table missing (no such family)
            continue
        for row in rows:
            fields = row.split()
            local_port = int(fields[1].rsplit(":", 1)[1], 16)  # hex port after the colon
            if local_port == port and fields[3] == "0A":  # state 0A = LISTEN
                inodes.add(fields[9])
    return inodes


def _read_nul_list(path):
    """Entries of a NUL separated /proc file; [] when unreadable (other user, gone)."""
    try:
        with open(path, "rb") as handle:
            return [part.decode("utf-8", "replace") for part in handle.read().split(b"\0") if part]
    except OSError:
        return []


def lookup_listener(port):
    """(pid, argv + env entries) of the process listening on `port`, or None."""
    inodes = {"socket:[%s]" % inode for inode in _listening_inodes(port)}
    if not inodes:
        return None
    for pid in sorted(int(p) for p in os.listdir("/proc") if p.isdigit()):
        try:
            links = [os.readlink("/proc/%d/fd/%s" % (pid, fd)) for fd in os.listdir("/proc/%d/fd" % pid)]
        except OSError:  # not ours to read, or exited meanwhile
            continue
        if inodes.intersection(links):
            argv = _read_nul_list("/proc/%d/cmdline" % pid)
            return pid, argv + _read_nul_list("/proc/%d/environ" % pid)
    return None  # listener exists but its owner is not readable: treated as foreign


def terminate_by_port(port, marker, dry_run=False, lookup=lookup_listener):
    """Stop the listener on `port` if it is ours; returns a one-line report."""
    found = lookup(port)
    if found is None:
        return "nothing listening"
    pid, cmdline = found
    if not may_terminate(cmdline, marker):  # foreign process: leave it alone
        return "refused: pid %d on port %d does not carry marker %s" % (pid, port, marker)
    if dry_run:
        return "would stop pid %d on port %d" % (pid, port)
    os.kill(pid, signal.SIGTERM)  # polite stop; the caller waits and checks
    return "stopped pid %d on port %d" % (pid, port)


def main(argv=None):
    """Entry used by mk/sim_ctl.mk: `terminate --port N --marker M [--dry-run]`."""
    parser = argparse.ArgumentParser(prog="python -m robot_body.ports.owner")
    parser.add_argument("action", choices=["terminate"])
    parser.add_argument("--port", type=int, required=True)
    parser.add_argument("--marker", required=True)
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)
    report = terminate_by_port(args.port, args.marker, args.dry_run)
    print(report)
    return 1 if report.startswith("refused") else 0  # a refusal is visible to make


if __name__ == "__main__":
    sys.exit(main())
