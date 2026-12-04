#!/usr/bin/env python3
"""测试：BOM 基础库合规（真实 PartClass + 本地CSV + 平替）。"""
import os
import sys
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, "..", "scripts"))
from bom_checker import check_bom  # noqa: E402
from knowledge_loader import load_basic_parts, load_replace_map  # noqa: E402


def _run(rows):
    return check_bom(rows, load_basic_parts(), load_replace_map())


class BomCheckerTest(unittest.TestCase):
    def test_extended_part_is_nonbasic(self):
        r = _run([{"Designator": "J1", "Comment": "TYPE-C", "Footprint": "SMD",
                   "LCSC": "C165948", "PartClass": "Extended Part"}])
        self.assertEqual(r["nonBasic"], 1)
        self.assertEqual(r["basic"], 0)

    def test_basic_csv_hit(self):
        # C25804 = 100nF 0603 基础库
        r = _run([{"Designator": "C1", "Comment": "100nF", "Footprint": "0603", "LCSC": "C25804"}])
        self.assertEqual(r["basic"], 1)

    def test_has_replacement_is_error(self):
        # 10uF 0603 在平替表里有基础库替代 -> ERROR
        r = _run([{"Designator": "C5", "Comment": "10uF", "Footprint": "0603", "LCSC": "C99999"}])
        self.assertTrue(any(i["level"] == "error" for i in r["issues"]))


if __name__ == "__main__":
    unittest.main()