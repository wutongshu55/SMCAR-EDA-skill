#!/usr/bin/env python3
"""测试：网表解析（真实嘉立创JSON网表 + Protel网表）。"""
import os
import sys
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, "..", "scripts"))
from netlist_parser import parse_netlist  # noqa: E402

EX = os.path.join(BASE, "..", "examples")


class NetlistParserTest(unittest.TestCase):
    def test_real_jialichuang_json_netlist(self):
        d = parse_netlist(os.path.join(EX, "real_555", "netlist.net"))
        self.assertGreaterEqual(len(d["components"]), 14)
        refs = {c["ref"] for c in d["components"]}
        self.assertIn("U1", refs)
        self.assertIn("U2", refs)
        # 真实网表应带 BOM（含 JLCPCB Part Class）
        self.assertTrue(d.get("bom"))
        self.assertEqual(d["bom"][0].get("PartClass"), "Extended Part")

    def test_protel_netlist(self):
        d = parse_netlist(os.path.join(EX, "demo_netlist.net"))
        self.assertEqual(len(d["components"]), 10)
        self.assertEqual(len(d["nets"]), 9)
        names = {n["name"] for n in d["nets"]}
        self.assertIn("VM_24V", names)
        self.assertIn("MOTOR_PWM", names)


if __name__ == "__main__":
    unittest.main()