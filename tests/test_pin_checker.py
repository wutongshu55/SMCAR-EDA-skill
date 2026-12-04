#!/usr/bin/env python3
"""测试：MCU 引脚复用冲突检测。"""
import os
import sys
import unittest

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(BASE, "..", "scripts"))
from pin_checker import check_pins  # noqa: E402
from knowledge_loader import load_mcu, load_rules  # noqa: E402


def _run(net_name, pin):
    parsed = {"components": [{"ref": "U1", "value": "STM32F103C8", "footprint": "LQFP48"}],
              "nets": [{"name": net_name, "nodes": [{"ref": "U1", "pin": pin}]}]}
    return check_pins(parsed, "STM32F103C8", load_rules(), load_mcu())


class PinCheckerTest(unittest.TestCase):
    def test_pa9_adc_conflict_with_uart(self):
        # PA9 复用 USART1_TX，不应作 ADC
        r = _run("SENSOR_ADC", "PA9")
        self.assertTrue(any(i["level"] == "error" for i in r["issues"]))

    def test_pa8_pwm_ok(self):
        # PA8 = TIM1_CH1，可作电机 PWM
        r = _run("MOTOR_PWM", "PA8")
        self.assertFalse(any(i["level"] == "error" for i in r["issues"]))

    def test_power_pin_skipped(self):
        # 电源脚 VDD 不参与复用冲突判定
        r = _run("3V3", "VDD")
        self.assertFalse(any(i.get("pin") == "VDD" for i in r["issues"]))


if __name__ == "__main__":
    unittest.main()