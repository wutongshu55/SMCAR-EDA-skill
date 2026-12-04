#!/usr/bin/env python3
"""测试：电气特性排雷（耐压 / 线宽 / LDO）。"""
import os
import sys
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, "..", "scripts"))
from electrical_checker import check_electrical  # noqa: E402
from knowledge_loader import load_rules  # noqa: E402


class ElectricalCheckerTest(unittest.TestCase):
    def test_cap_overvoltage_on_24v(self):
        parsed = {"components": [], "nets": [
            {"name": "VM_24V", "nodes": [{"ref": "C5", "pin": "1"}], "voltage": 24}]}
        bom = [{"Designator": "C5", "Comment": "10uF", "Footprint": "0603",
                "Voltage": "16", "Category": "Cap"}]
        r = check_electrical(parsed, bom, load_rules())
        self.assertTrue(any("耐压" in i["message"] for i in r["issues"]))

    def test_high_current_trace_too_narrow(self):
        parsed = {"components": [], "nets": [
            {"name": "VM_24V", "nodes": [], "wireWidth": 0.25}]}
        r = check_electrical(parsed, [], load_rules())
        self.assertTrue(any("线宽" in i["message"] for i in r["issues"]))

    def test_ldo_dropout_warning(self):
        parsed = {"components": [], "nets": [
            {"name": "5V", "nodes": [{"ref": "U2", "pin": "1"}], "voltage": 5},
            {"name": "3V3", "nodes": [{"ref": "U2", "pin": "2"}], "voltage": 3.3}]}
        bom = [{"Designator": "U2", "Comment": "AMS1117-3.3", "Category": "LDO"}]
        r = check_electrical(parsed, bom, load_rules())
        self.assertTrue(any("LDO" in i["message"] for i in r["issues"]))


if __name__ == "__main__":
    unittest.main()