"""Terminate-by-port decision: never kill a process that is not ours."""
import unittest

from robot_body.ports.owner import may_terminate

MARK = "ROBOT_BODY_SIM=demo"


class PortOwnerDecision(unittest.TestCase):
    def test_port_owner_marker_as_argv_element(self):
        self.assertTrue(may_terminate(["python", "-m", "sim", MARK], MARK))

    def test_port_owner_marker_as_env_entry(self):
        # env entries are passed after argv as KEY=value strings
        self.assertTrue(may_terminate(["python", "-m", "sim", "PATH=/bin", MARK], MARK))

    def test_port_owner_foreign_process_refused(self):
        self.assertFalse(may_terminate(["ollama", "serve"], MARK))

    def test_port_owner_substring_is_not_a_match(self):
        # the marker inside a longer element must not count
        self.assertFalse(may_terminate(["python", "x" + MARK], MARK))
        self.assertFalse(may_terminate(["python", MARK + "2"], MARK))
        self.assertFalse(may_terminate(["python", "--arg=" + MARK], MARK))

    def test_port_owner_empty_inputs_refused(self):
        self.assertFalse(may_terminate([], MARK))
        self.assertFalse(may_terminate(["python"], ""))
        self.assertFalse(may_terminate(["python", ""], ""))
        self.assertFalse(may_terminate(None, MARK))
        self.assertFalse(may_terminate(["python", MARK], None))

    def test_port_owner_non_string_elements_refused(self):
        self.assertFalse(may_terminate([b"python", 1], MARK))

    def test_port_owner_string_cmdline_refused(self):
        # a single string would match by character: refuse it
        self.assertFalse(may_terminate("python " + MARK, MARK))


class TerminateEntry(unittest.TestCase):
    def test_terminate_nothing_listening_is_a_noop(self):
        from robot_body.ports.owner import terminate_by_port
        # port 1 is never ours and nobody should listen there
        self.assertEqual(terminate_by_port(1, MARK, dry_run=True), "nothing listening")

    def test_terminate_refuses_foreign_listener(self):
        from robot_body.ports import owner
        # inject a fake listener lookup: a process without our marker
        text = owner.terminate_by_port(
            8001, MARK, dry_run=True, lookup=lambda port: (4242, ["ollama", "serve"]))
        self.assertTrue(text.startswith("refused"))
        self.assertIn("4242", text)

    def test_terminate_accepts_own_listener_dry_run(self):
        from robot_body.ports import owner
        text = owner.terminate_by_port(
            8001, MARK, dry_run=True, lookup=lambda port: (4242, ["sim", MARK]))
        self.assertTrue(text.startswith("would stop"))


if __name__ == "__main__":
    unittest.main()
