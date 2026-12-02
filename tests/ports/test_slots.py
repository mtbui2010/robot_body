"""Ports slot formula and clash check (pure functions)."""
import unittest

from robot_body.ports.slots import Ports, check_clash, ports_for


class SlotFormula(unittest.TestCase):
    def test_slot0_humble(self):
        # slot 0, humble: the base values of the formula
        self.assertEqual(ports_for(0, "humble"), Ports(8001, 8101, 9001, 31, 41))

    def test_slot0_jazzy(self):
        # jazzy adds 1 to every value
        self.assertEqual(ports_for(0, "jazzy"), Ports(8002, 8102, 9002, 32, 42))

    def test_slot1_humble(self):
        # one slot adds 10 to ports and 20 to ROS domains
        self.assertEqual(ports_for(1, "humble"), Ports(8011, 8111, 9011, 51, 61))

    def test_slot1_jazzy(self):
        self.assertEqual(ports_for(1, "jazzy"), Ports(8012, 8112, 9012, 52, 62))

    def test_unknown_distro_raises(self):
        with self.assertRaises(ValueError):
            ports_for(0, "iron")

    def test_slot_out_of_range_raises(self):
        # slot 10 would put the API port on the proof range
        for bad in (-1, 10, 1.5, True):
            with self.assertRaises(ValueError):
                ports_for(bad, "humble")

    def test_all_values_distinct_over_all_slots(self):
        # no two (slot, distro) pairs share any port or ROS domain
        api =[ports_for(s, d).api for s in range(10) for d in ("humble", "jazzy")]
        self.assertEqual(len(api), len(set(api)))
        doms = [v for s in range(10) for d in ("humble", "jazzy")
                for v in (ports_for(s, d).ros_domain, ports_for(s, d).proof_domain)]
        self.assertEqual(len(doms), len(set(doms)))
        self.assertLessEqual(max(doms), 232)  # ROS_DOMAIN_ID upper bound


class Clash(unittest.TestCase):
    def test_no_clash(self):
        self.assertEqual(check_clash({"a": 0, "b": 1}), [])

    def test_same_slot_reported(self):
        problems = check_clash({"a": 0, "b": 0})
        self.assertEqual(len(problems), 1)
        self.assertIn("a", problems[0])
        self.assertIn("b", problems[0])

    def test_bad_slot_reported(self):
        self.assertTrue(check_clash({"a": 10}))

    def test_deterministic_order(self):
        first = check_clash({"z": 2, "a": 2, "m": 3, "b": 3})
        self.assertEqual(first, check_clash({"b": 3, "m": 3, "a": 2, "z": 2}))


if __name__ == "__main__":
    unittest.main()
