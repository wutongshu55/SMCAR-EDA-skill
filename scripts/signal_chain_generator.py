#!/usr/bin/env python3
"""电磁信号调理电路生成器 - 运放+PGA参考电路及阻容参数计算"""

import json
import argparse
import sys
from pathlib import Path
from typing import Dict

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 运放数据库
OPAMP_DATABASE = {
    "OPA2350": {
        "type": "rail-to-rail",
        "vsupply": [2.7, 5.5],
        "gbw_mhz": 38,
        "slew_rate": 22,
        "noise_nv": 14,
        "i_bias": "1pA",
        "package": "MSOP-8",
        "channels": 2,
    },
    "LM358": {
        "type": "general",
        "vsupply": [3.0, 32],
        "gbw_mhz": 1,
        "slew_rate": 0.5,
        "noise_nv": 40,
        "i_bias": "45nA",
        "package": "SOIC-8",
        "channels": 2,
    },
    "MCP6002": {
        "type": "rail-to-rail",
        "vsupply": [1.8, 6.0],
        "gbw_mhz": 1,
        "slew_rate": 0.6,
        "noise_nv": 28,
        "i_bias": "1pA",
        "package": "MSOP-8",
        "channels": 2,
    },
}

# 数字电位器 (PGA用)
DIGIPOT_DATABASE = {
    "MCP41010": {" resistance": "10kΩ", "steps": 256, "interface": "SPI"},
    "MCP41100": {"resistance": "100kΩ", "steps": 256, "interface": "SPI"},
    "AD8403": {"resistance": "10kΩ", "steps": 256, "interface": "SPI"},
}


class SignalChainGenerator:
    """信号调理电路生成器"""

    def __init__(self):
        self.opamps = OPAMP_DATABASE
        self.digipots = DIGIPOT_DATABASE

    def generate_electromagnetic(self, sensor_type: str = "电感线圈",
                                 target_gain: float = 100.0) -> Dict:
        """生成电磁信号调理电路

        电磁门检测典型需求：
        - 微弱信号（mV级）放大到ADC可测范围（0-3.3V）
        - 需要带通滤波（去除工频干扰和高频噪声）
        - 可调增益适应不同距离
        """
        # 推荐运放
        opamp = self._recommend_opamp(target_gain)

        # 两级放大架构
        stage1_gain = 10.0  # 第一级固定增益
        stage2_gain = target_gain / stage1_gain

        # 第一级：仪表放大器配置
        r_feedback_1 = 100.0  # kΩ
        r_input_1 = r_feedback_1 / (stage1_gain - 1) if stage1_gain > 1 else 10.0
        r_input_1 = self._nearest_std(r_input_1)

        # 带通滤波器参数
        # 高通截止 1kHz (去除工频50Hz)
        # 低通截止 20kHz (智能车电磁信号典型频率)
        f_highpass = 1.0  # kHz
        f_lowpass = 20.0  # kHz

        c_highpass = 1 / (2 * 3.14159 * f_highpass * 1000 * r_input_1 * 1000) * 1e9  # nF
        c_highpass = self._nearest_std_cap(c_highpass)

        r_lowpass = 10.0  # kΩ
        c_lowpass = 1 / (2 * 3.14159 * f_lowpass * 1000 * r_lowpass * 1000) * 1e9  # nF
        c_lowpass = self._nearest_std_cap(c_lowpass)

        return {
            "application": "电磁信号调理",
            "sensor": sensor_type,
            "architecture": "两级运放 + 带通滤波 + 数字电位器PGA",
            "total_gain": f"{target_gain:.0f}x",
            "stage1": {
                "topology": "非反相放大器",
                "opamp": opamp,
                "gain": f"{stage1_gain:.0f}x",
                "r_feedback": f"{r_feedback_1:.0f}kΩ",
                "r_input": f"{r_input_1:.0f}kΩ",
                "highpass_filter": {
                    "c": f"{c_highpass:.1f}nF",
                    "fc": f"{f_highpass:.0f}kHz",
                    "purpose": "去除50Hz工频干扰",
                },
            },
            "stage2": {
                "topology": "程控增益放大器(PGA)",
                "opamp": opamp,
                "gain": f"{stage2_gain:.0f}x",
                "digipot": "MCP41010",
                "gain_range": "1x-11x (SPI可调)",
                "lowpass_filter": {
                    "r": f"{r_lowpass:.0f}kΩ",
                    "c": f"{c_lowpass:.1f}nF",
                    "fc": f"{f_lowpass:.0f}kHz",
                    "purpose": "抑制高频噪声",
                },
            },
            "adc_recommendation": {
                "resolution": "12bit",
                "sample_rate": "≥1MSPS",
                "vref": "3.3V",
                "note": "建议使用MCU内置ADC，加基准电压源提高精度",
            },
            "layout_tips": [
                "运放输入走线尽量短，远离PWM/电机驱动走线",
                "信号地与功率地单点连接",
                "运放电源加100nF去耦电容",
                "输入端加TVS管防静电",
            ],
        }

    def _recommend_opamp(self, gain: float) -> str:
        """推荐运放"""
        # 电磁信号调理优先低噪声、轨到轨
        return "OPA2350"

    def _nearest_std(self, value: float) -> float:
        """最近E24标准电阻值 (kΩ)"""
        e24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0,
               3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1, 10.0]
        # 简化处理
        std_all = e24 + [v * 10 for v in e24] + [v * 100 for v in e24]
        return min(std_all, key=lambda x: abs(x - value))

    def _nearest_std_cap(self, value: float) -> float:
        """最近标准电容值 (nF)"""
        std = [0.1, 1.0, 2.2, 4.7, 10, 22, 47, 100, 220, 470, 1000]
        return min(std, key=lambda x: abs(x - value))


def main():
    parser = argparse.ArgumentParser(description="电磁信号调理电路生成器")
    parser.add_argument("--input", default="电磁信号调理", help="应用描述")
    parser.add_argument("--sensor", default="电感线圈", help="传感器类型")
    parser.add_argument("--gain", type=float, default=100.0, help="目标总增益")
    parser.add_argument("--output", help="输出JSON文件路径")

    args = parser.parse_args()

    try:
        gen = SignalChainGenerator()
        result = gen.generate_electromagnetic(args.sensor, args.gain)

        print(f"\n📡 {result['application']}电路设计 ({result['sensor']})")
        print(f"架构: {result['architecture']}")
        print(f"总增益: {result['total_gain']}")
        print("\n" + json.dumps(result, ensure_ascii=False, indent=2))

        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(result, f, ensure_ascii=False, indent=2)
            print(f"\n✓ 结果已保存到: {output_path}")

        return 0

    except Exception as e:
        print(f"✗ 错误: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
