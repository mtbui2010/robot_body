"""Ports slot formula and clash check (pure functions)."""
import unittest

from robot_body.ports.slots import MODE_OFFSET, Ports, check_clash, ports_for, registry_problems


class SlotFormula(unittest.TestCase):
    def test_slot0_humble_mujoco(self):
        # slot 0: the real robot 8200, its first sim (mujoco) 8201; proof, scene and domains follow the distro
        self.assertEqual(ports_for(0, "humble", "mujoco"), Ports(8200, 8201, 8101, 9001, 31, 41))

    def test_sim_port_follows_the_mode_not_the_distro(self):
        # the owner's rule: mujoco 8201, issac 8202, symbolic 8203, on every distro
        for distro in ("humble", "jazzy"):
            self.assertEqual([ports_for(0, distro, m).api for m in ("mujoco", "issac", "symbolic")], [8201, 8202, 8203])

    def test_isaac_is_the_same_sim_as_issac(self):
        self.assertEqual(ports_for(0, "humble", "isaac"), ports_for(0, "humble", "issac"))

    def test_real_port_has_no_distro_or_mode_offset(self):
        self.assertEqual({ports_for(0, d, m).real for d in ("humble", "jazzy") for m in MODE_OFFSET}, {8200})

    def test_slot1_is_the_second_robot(self):
        # one slot adds 10 to ports and 20 to ROS domains: real 8210, mujoco 8211, issac 8212, symbolic 8213
        self.assertEqual(ports_for(1, "humble"), Ports(8210, 8211, 8111, 9011, 51, 61))
        self.assertEqual(ports_for(1, "jazzy", "symbolic"), Ports(8210, 8213, 8112, 9012, 52, 62))

    def test_default_mode_is_mujoco(self):
        self.assertEqual(ports_for(0, "jazzy"), ports_for(0, "jazzy", "mujoco"))

    def test_unknown_distro_raises(self):
        with self.assertRaises(ValueError):
            ports_for(0, "iron")

    def test_unknown_mode_raises(self):
        with self.assertRaises(ValueError):
            ports_for(0, "humble", "gazebo")

    def test_slot_out_of_range_raises(self):
        # slot 10 would push the ROS domains past 232
        for bad in (-1, 10, 1.5, True):
            with self.assertRaises(ValueError):
                ports_for(bad, "humble")

    def test_all_values_distinct_over_all_slots(self):
        # no two (slot, mode) pairs share a sim port, none shares the real port, and domains stay apart
        sim = [ports_for(s, "humble", m).api for s in range(10) for m in ("mujoco", "issac", "symbolic")]
        real = [ports_for(s, "humble").real for s in range(10)]
        self.assertEqual(len(sim + real), len(set(sim + real)))
        doms = [v for s in range(10) for d in ("humble", "jazzy")
                for v in (ports_for(s, d).ros_domain, ports_for(s, d).proof_domain)]
        self.assertEqual(len(doms), len(set(doms)))
        self.assertLessEqual(max(doms), 232)  # ROS_DOMAIN_ID upper bound

    def test_the_formula_has_no_problem(self):
        self.assertEqual(registry_problems(), [])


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
