#!/usr/bin/env python3
"""测试：板级测试程序生成器（按原理图/网表识别模块并生成 C 自检）。"""
import os
import sys
import subprocess
import tempfile
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
GEN = os.path.join(BASE, "..", "scripts", "test_program_generator.py")
EX = os.path.join(BASE, "..", "examples")


class TestProgramGeneratorTest(unittest.TestCase):
    def test_generates_module_tests_for_board22(self):
        out = tempfile.mkdtemp()
        r = subprocess.run([sys.executable, GEN, "--project", os.path.join(EX, "board22.json"),
                            "--mcu", "STC32G", "--out", out],
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        cpath = os.path.join(out, "board_selftest.c")
        self.assertTrue(os.path.exists(cpath))
        with open(cpath, encoding="utf-8") as f:
            code = f.read()
        # board22 有电机PWM/电磁ADC/I2C/电源 -> 应生成对应测试
        for fn in ["test_power_rails", "test_motor_pwm", "test_adc_sensor", "test_i2c_oled"]:
            self.assertIn(fn, code)
        self.assertTrue(os.path.exists(os.path.join(out, "pin_def.h")))


if __name__ == "__main__":
    unittest.main()