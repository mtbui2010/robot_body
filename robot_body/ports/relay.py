"""Run a command, pass its output through unchanged and keep a copy. Linux/POSIX only."""
import fcntl
import os
import pty
import select
import subprocess
import termios

TAIL_BYTES = 20000  # enough to find the reason of a failure
LOG_LIMIT = 5_000_000  # bytes of output copied into the run log: a server may talk for weeks


def _channel(target):
    """(read end, write end) for the child: a terminal where ours is one, so prompts still work."""
    if not os.isatty(target):  # a pipe or a file stays a pipe for the child
        return os.pipe()
    read_end, write_end = pty.openpty()  # a terminal stays a terminal
    size = fcntl.ioctl(target, termios.TIOCGWINSZ, bytes(8))  # same width as the real screen
    fcntl.ioctl(write_end, termios.TIOCSWINSZ, size)
    return read_end, write_end


def open_log(path):
    """An empty run log opened for appending, or None: a log we cannot write must not stop a run."""
    try:
        os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
        open(path, "wb").close()  # one log per run, overwritten by the next
        return open(path, "ab")  # appending: the verdict lines written by others stay
    except OSError as err:
        print("no run log %s (%s)" % (path, err), flush=True)
        return None


def _same_file(first, second):
    """True when two descriptors point at the same terminal, pipe or file."""
    a, b = os.fstat(first), os.fstat(second)  # stat both sides
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)


class Relay:
    """The child process of one `make run`; its stdin is ours, its output goes through here."""

    def __init__(self, command, env, log_path):
        self.log = open_log(log_path)  # before the start: nothing may fail once the child runs
        self.room = LOG_LIMIT  # bytes of output the log still takes
        out_read, out_write = _channel(1)  # stdout first
        self.targets = {out_read: 1}
        err_write = out_write  # one channel keeps the order of the two streams
        if not _same_file(1, 2):
            err_read, err_write = _channel(2)
            self.targets[err_read] = 2
        # stdin is inherited
        self.process = subprocess.Popen(command, env=env, stdout=out_write, stderr=err_write)
        for descriptor in {out_write, err_write}:  # ours must close, or EOF never comes
            os.close(descriptor)
        self.tail = b""  # last bytes seen
        self.seen = set()  # the marker texts that have appeared
        self.markers = []  # texts to watch for

    def pump(self, wait):
        """Pass on what the child wrote within `wait` seconds; True when something came."""
        if not self.targets:  # the child closed everything
            select.select([], [], [], wait)  # nothing left to read: just wait
            return False
        ready = select.select(list(self.targets), [], [], wait)[0]  # readable channels
        got = False
        for descriptor in ready:
            try:
                data = os.read(descriptor, 4096)
            except OSError:  # a terminal channel ends with EIO
                data = b""
            if not data:  # end of this channel
                os.close(descriptor)
                del self.targets[descriptor]
                continue
            self._keep(self.targets[descriptor], data)  # pass it on
            got = True
        return got

    def _keep(self, target, data):
        """Show `data`, log it, remember its end and note the markers in it."""
        self._show(target, data)
        self._copy(data)
        recent = self.tail[-200:] + data  # a marker may be split over two reads
        self.seen.update(m for m in self.markers if m.encode() in recent)
        self.tail = (self.tail + data)[-TAIL_BYTES:]

    def _show(self, target, data):
        """Write to our own screen; when that fails the child's output is still drained."""
        view = memoryview(data)  # write may be partial
        try:
            while view:
                view = view[os.write(target, view):]
        except OSError:  # screen gone or full: the server must not lose its reader
            return

    def _copy(self, data):
        """The same bytes into the run log, up to LOG_LIMIT; a failing log is given up."""
        if self.log is None or self.room <= 0:
            return
        self.room -= len(data)
        if self.room <= 0:  # say once why the log ends here
            data += b"\n[run log: further output is no longer copied]\n"
        try:
            self.log.write(data)
            self.log.flush()
        except OSError:  # disk full or gone
            self.log = None

    def watch_for(self, markers):
        """Note these texts from now on, also those already in the kept output."""
        self.markers = markers
        # the spec may arrive after the server's first lines
        self.seen.update(m for m in markers if m.encode() in self.tail)

    def text(self):
        """The end of the output as text."""
        return self.tail.decode("utf-8", "replace")  # undecodable bytes must not crash the verdict

    def close(self):
        """Read what is left (servers started in the background may keep the channel open)."""
        for _ in range(100):  # bounded: a chatty server must not hold us
            if not self.pump(0.05):
                break
        for descriptor in list(self.targets):  # stop listening to the background servers
            os.close(descriptor)
        self.targets = {}
        if self.log is not None:
            self.log.close()
