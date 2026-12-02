import unittest

import robot_body


class Smoke(unittest.TestCase):
    def test_imports(self):
        self.assertEqual(robot_body.__name__, 'robot_body')
