#!/usr/bin/env python3
"""端到端测试：analyze.py 真实工程/网表 → 生成 report.md + pin_def.h。"""
import os
import sys
import subprocess
import tempfile
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
ANALYZE = os.path.join(BASE, "..", "scripts", "analyze.py")
EX = os.path.join(BASE, "..", "examples")


def _run(args):
    return subprocess.run([sys.executable, ANALYZE] + args + ["--out", tempfile.mkdtemp()],
                          capture_output=True, text=True, encoding="utf-8")


class AnalyzeE2ETest(unittest.TestCase):
    def test_real_555_project_netlist(self):
        # 真实嘉立创工程导出的网表（真实接入，非预设）
        r = _run(["--netlist", os.path.join(EX, "real_555", "netlist.net"),
                  "--mcu", "STM32F103C8"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("分析完成", r.stdout)
        self.assertIn("14", r.stdout if "14" in r.stdout else "分析完成")

    def test_demo_netlist_expected_counts(self):
        r = _run(["--netlist", os.path.join(EX, "demo_netlist.net"),
                  "--bom", os.path.join(EX, "demo_bom.csv"), "--mcu", "STM32F103C8"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("6 ERROR / 4 WARN", r.stdout)

    def test_demo_project_mode(self):
        r = _run(["--project", os.path.join(EX, "demo_project.json"), "--mcu", "STM32F103C8"])
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("分析完成", r.stdout)


if __name__ == "__main__":
    unittest.main()