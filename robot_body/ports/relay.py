"""Run a command, pass its output through unchanged and keep a copy. Linux/POSIX only."""
import fcntl
import os
import pty
import select
import subprocess
import termios

TAIL_BYTES = 20000  # enough to find the reason of a failure


def _channel(target):
    """(read end, write end) for the child: a terminal where ours is one, so prompts still work."""
    if not os.isatty(target):  # a pipe or a file stays a pipe for the child
        return os.pipe()
    read_end, write_end = pty.openpty()  # a terminal stays a terminal
    size = fcntl.ioctl(target, termios.TIOCGWINSZ, bytes(8))  # same width as the real screen
    fcntl.ioctl(write_end, termios.TIOCSWINSZ, size)
    return read_end, write_end


def _same_file(first, second):
    """True when two descriptors point at the same terminal, pipe or file."""
    a, b = os.fstat(first), os.fstat(second)  # stat both sides
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)


class Relay:
    """The child process of one `make run`; its stdin is ours, its output goes through here."""

    def __init__(self, command, env, log_path):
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
        os.makedirs(os.path.dirname(log_path) or ".", exist_ok=True)
        self.log = open(log_path, "wb")  # one log per run, overwritten by the next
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
        view = memoryview(data)  # write may be partial
        while view:
            view = view[os.write(target, view):]
        self.log.write(data)  # the same bytes into the run log
        self.log.flush()
        recent = self.tail[-200:] + data  # a marker may be split over two reads
        self.seen.update(m for m in self.markers if m.encode() in recent)
        self.tail = (self.tail + data)[-TAIL_BYTES:]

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
        self.log.close()
