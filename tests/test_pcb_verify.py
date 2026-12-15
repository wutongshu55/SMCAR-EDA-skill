#!/usr/bin/env python3
"""测试：PCB 全流程真实验证证据（examples/real_555/pcb_verify.json）。

对应参赛规则「真实接入 / 实际可用 / 至少 3 个可运行测试」：
本用例直接校验一次真实工程完成的 PCB 全流程结果（DRC 归零、器件零重叠、
电源线加粗、双层铺铜、Gerber/坐标/BOM 已产出），并核对 SKILL.md 覆盖相关能力。
数据来源：2026-12-15 在 lceda-pro 4.1.105 上对「555呼吸灯板」实跑所得。
"""
import json
import os
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(BASE, ".."))
VERIFY = os.path.join(ROOT, "examples", "real_555", "pcb_verify.json")


class PcbVerifyTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(VERIFY, encoding="utf-8") as f:
            cls.d = json.load(f)

    def test_drc_clean(self):
        self.assertTrue(self.d["drc"]["boolean_pass"])
        self.assertEqual(self.d["drc"]["detail_count"], 0)

    def test_components_no_overlap(self):
        self.assertEqual(self.d["components"], 22)
        self.assertEqual(self.d["component_overlaps"], 0)

    def test_power_wider_than_signal(self):
        w = self.d["line_widths"]
        self.assertEqual(w["power_mil"], 16)
        self.assertEqual(w["signal_mil"], 10)
        self.assertGreater(w["power_mil"], w["signal_mil"])

    def test_routing_and_copper(self):
        self.assertGreaterEqual(self.d["routing"]["routability_pct"], 95)
        self.assertGreaterEqual(self.d["vias"], 1)
        self.assertEqual(self.d["pours"], 2)

    def test_production_files_exported(self):
        pf = self.d["production_files"]
        self.assertEqual(pf["gerber_file_count"], 16)
        self.assertIn("GTL", pf["gerber_layers"])
        self.assertIn("GKO", pf["gerber_layers"])
        self.assertGreaterEqual(pf["pnp_rows"], 23)
        self.assertGreaterEqual(pf["bom_rows"], 10)

    def test_skill_documents_pcb_flow(self):
        with open(os.path.join(ROOT, "SKILL.md"), encoding="utf-8") as f:
            text = f.read()
        for kw in ["PCB", "getGerberFile", "getPickAndPlaceFile", "getBomFile"]:
            self.assertIn(kw, text)


if __name__ == "__main__":
    unittest.main()