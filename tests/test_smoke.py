import unittest

import robot_base


class Smoke(unittest.TestCase):
    def test_imports(self):
        self.assertEqual(robot_base.__name__, 'robot_base')
