"""robot_body.ports.verdict: the checks, the failure reason and the one verdict line of `make run`."""
import socket
import threading
import unittest
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from robot_body.ports import verdict


class _Missing(BaseHTTPRequestHandler):
    """A server that answers 404: it is up, the path is just not there."""

    def do_GET(self):
        self.send_response(404)
        self.end_headers()

    def log_message(self, *args):
        pass


def closed_port():
    """A port nothing listens on."""
    with socket.socket() as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


class Checks(unittest.TestCase):
    def serve(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), _Missing)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        return server.server_address[1]

    def test_any_http_answer_means_ready(self):
        port = self.serve()
        self.assertEqual(verdict.check_once("http http://127.0.0.1:%d/x" % port)[0], "ready")
        self.assertEqual(verdict.check_once("tcp 127.0.0.1 %d" % port)[0], "ready")

    def test_a_closed_port_is_waiting(self):
        port = closed_port()
        self.assertEqual(verdict.check_once("http http://127.0.0.1:%d/" % port)[0], "waiting")
        self.assertEqual(verdict.check_once("tcp 127.0.0.1 %d" % port)[0], "waiting")

    def test_probe_exit_codes(self):
        self.assertEqual(verdict.check_once("probe true")[0], "ready")
        self.assertEqual(verdict.check_once("probe exit 3")[0], "finished")
        self.assertEqual(verdict.check_once("probe echo it died; exit 2"), ("failed", "it died"))
        self.assertEqual(verdict.check_once("probe exit 1")[0], "waiting")

    def test_wait_is_bounded_and_names_what_did_not_answer(self):
        port = closed_port()
        state, reason = verdict.wait_ready(["tcp 127.0.0.1 %d" % port], 0.5)
        self.assertEqual(state, "failed")
        self.assertIn("tcp 127.0.0.1 %d" % port, reason)

    def test_a_failed_check_ends_the_wait_at_once(self):
        state, reason = verdict.wait_ready(["probe echo gone; exit 2"], 60)
        self.assertEqual((state, reason), ("failed", "gone"))

    def test_nothing_to_check_is_never_ready(self):
        self.assertEqual(verdict.wait_ready([], 1)[0], "failed")


class Lines(unittest.TestCase):
    def test_spec_keeps_every_repeated_key(self):
        spec = verdict.parse_spec("api=http://h:1\ncheck=probe true\ncheck=probe false\nalso=scene x\n")
        self.assertEqual(spec["api"], "http://h:1")
        self.assertEqual(spec["check"], ["probe true", "probe false"])
        self.assertEqual(spec["also"], ["scene x"])

    def test_running_line(self):
        spec = verdict.parse_spec("api=http://127.0.0.1:1\nalso=scene http://127.0.0.1:2\n"
                                  "log=/l\nstop=make terminate 1 2\n")
        self.assertEqual(verdict.verdict_line("RUNNING", "toy", "mujoco", spec, "/run.log"),
                         "RUNNING toy mujoco: API http://127.0.0.1:1, scene http://127.0.0.1:2, "
                         "log /l, stop: make terminate 1 2")

    def test_reason_prefers_the_cancel_then_a_failure_word(self):
        text = "port 1: pid 2\ncancelled by the user\nport 1 is held: scene not started\n"
        self.assertEqual(verdict.failure_reason(text, 2), "cancelled by the user")
        text = "pip: failed to build\nbye\nmake[1]: *** [Makefile:3: run] Error 1\n"
        self.assertEqual(verdict.failure_reason(text, 2), "pip: failed to build")
        self.assertEqual(verdict.failure_reason("", 2), "make run ended with exit 2")


if __name__ == "__main__":
    unittest.main()
