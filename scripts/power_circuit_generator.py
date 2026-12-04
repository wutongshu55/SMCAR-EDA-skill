#!/usr/bin/env python3
"""电源电路参数计算器 - DCDC/LDO外围参数计算"""

import json
import argparse
import sys
from pathlib import Path
from typing import Dict, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 芯片数据库（简化版）
CHIP_DATABASE = {
    "TPS563201": {
        "type": "buck",
        "vin_min": 4.5, "vin_max": 17,
        "vout_min": 0.8, "vout_max": 7,
        "iout_max": 3.0,
        "vref": 0.8,  # 反馈参考电压
        "fsw": 2000,  # 开关频率 kHz
        "r_low_typ": 100,  # 推荐下反馈电阻 (kΩ)
        "inductor_range": [1.0, 4.7],
        "cout_range": [10, 47],
        "efficiency_typ": 0.90,
    },
    "TPS54331": {
        "type": "buck",
        "vin_min": 3.5, "vin_max": 28,
        "vout_min": 0.8, "vout_max": 25,
        "iout_max": 3.0,
        "vref": 0.8,
        "fsw": 570,
        "r_low_typ": 100,
        "inductor_range": [6.8, 15],
        "cout_range": [22, 100],
        "efficiency_typ": 0.85,
    },
    "MP2359": {
        "type": "buck",
        "vin_min": 4.5, "vin_max": 24,
        "vout_min": 0.81, "vout_max": 20,
        "iout_max": 1.2,
        "vref": 0.81,
        "fsw": 1400,
        "r_low_typ": 100,
        "inductor_range": [2.2, 10],
        "cout_range": [10, 22],
        "efficiency_typ": 0.85,
    },
    "AMS1117-3.3": {
        "type": "ldo",
        "vout": 3.3,
        "iout_max": 1.0,
        "dropout": 1.1,
        "quiescent_current": 0.005,
    },
    "LM1117-3.3": {
        "type": "ldo",
        "vout": 3.3,
        "iout_max": 0.8,
        "dropout": 1.2,
        "quiescent_current": 0.005,
    },
    "RT9013-3.3": {
        "type": "ldo",
        "vout": 3.3,
        "iout_max": 0.3,
        "dropout": 0.2,
        "quiescent_current": 0.025,
    },
}


class PowerCircuitGenerator:
    """电源电路参数计算器"""

    def __init__(self):
        self.chips = CHIP_DATABASE

    def parse_requirement(self, requirement: str) -> Dict:
        """解析需求字符串，如"7.4V转5V 2A"
        
        Returns:
            {"vin": 7.4, "vout": 5.0, "iout": 2.0, "topology": "buck"}
        """
        import re

        result = {"topology": None, "vin": None, "vout": None, "iout": None}

        # 提取电压
        voltages = re.findall(r'(\d+\.?\d*)\s*V', requirement, re.IGNORECASE)
        if len(voltages) >= 2:
            result["vin"] = float(voltages[0])
            result["vout"] = float(voltages[1])
        elif len(voltages) == 1:
            result["vout"] = float(voltages[0])

        # 提取电流
        currents = re.findall(r'(\d+\.?\d*)\s*A', requirement, re.IGNORECASE)
        if currents:
            result["iout"] = float(currents[0])
        else:
            result["iout"] = 0.5  # 默认500mA

        # 判断拓扑
        req_lower = requirement.lower()
        if "ldo" in req_lower:
            result["topology"] = "ldo"
        elif "buck" in req_lower or "dcdc" in req_lower:
            result["topology"] = "buck"
        elif "boost" in req_lower:
            result["topology"] = "boost"
        else:
            # 自动判断：vin > vout → buck, vin < vout → boost
            if result["vin"] and result["vout"]:
                if result["vin"] > result["vout"]:
                    result["topology"] = "buck"
                else:
                    result["topology"] = "boost"

        return result

    def recommend_chip(self, vin: float, vout: float, iout: float, topology: str) -> list:
        """推荐合适的芯片"""
        suitable = []

        for chip_name, chip in self.chips.items():
            if chip["type"] != topology:
                continue

            # 检查电压电流范围
            if topology == "buck":
                if not (chip["vin_min"] <= vin <= chip["vin_max"]):
                    continue
                if not (chip["vout_min"] <= vout <= chip["vout_max"]):
                    continue
                if iout > chip["iout_max"]:
                    continue

                # 计算效率
                efficiency = chip["efficiency_typ"]
                suitable.append({
                    "chip": chip_name,
                    "type": topology,
                    "efficiency": f"{efficiency*100:.0f}%",
                    "score": efficiency,
                })

            elif topology == "ldo":
                if chip.get("vout") != vout:
                    continue
                if iout > chip["iout_max"]:
                    continue

                # 计算功耗
                power_diss = (vin - vout) * iout
                suitable.append({
                    "chip": chip_name,
                    "type": topology,
                    "power_dissipation": f"{power_diss:.2f}W",
                    "iout_max": chip["iout_max"],
                    "score": -power_diss,  # 功耗越低越好
                })

        # 按score排序
        suitable.sort(key=lambda x: x["score"], reverse=True)
        return suitable

    def calc_buck_parameters(self, chip_name: str, vin: float, vout: float,
                            iout: float) -> Dict:
        """计算Buck电路外围参数"""
        if chip_name not in self.chips:
            raise ValueError(f"不支持的芯片: {chip_name}")

        chip = self.chips[chip_name]

        # 反馈电阻计算
        vref = chip["vref"]
        r_low = chip["r_low_typ"]  # kΩ
        r_high = (vout / vref - 1) * r_low  # kΩ

        # 标准电阻值
        r_high_std = self._nearest_std_resistor(r_high)

        # 电感计算
        fsw = chip["fsw"] * 1000  # Hz
        delta_i = 0.3 * iout  # 纹波电流 30%
        l = (vin - vout) * vout / (vin * fsw * delta_i) * 1e6  # uH
        l_std = self._nearest_std_inductor(l)

        # 输出电容
        cout_min = chip["cout_range"][0]
        cout_typ = 22  # uF 典型值

        # 输入电容
        cin = 10  # uF

        # 功率损耗估算
        efficiency = chip["efficiency_typ"]
        pin = vout * iout / efficiency
        ploss = pin - vout * iout

        return {
            "chip": chip_name,
            "topology": "buck",
            "input": {"vin": vin, "iin": f"{iout/efficiency:.2f}A"},
            "output": {"vout": vout, "iout": iout, "pout": f"{vout*iout:.1f}W"},
            "feedback": {
                "vref": f"{vref}V",
                "r_high": f"{r_high_std}kΩ",
                "r_low": f"{r_low}kΩ",
                "actual_vout": f"{vref*(1+r_high_std/r_low):.3f}V",
            },
            "inductor": {
                "value": f"{l_std}uH",
                "calculated": f"{l:.1f}uH",
                "sat_current": f">{iout*1.5:.1f}A",
            },
            "output_cap": {
                "value": f"{cout_typ}uF",
                "type": "X5R/X7R陶瓷",
                "esr": "<50mΩ",
            },
            "input_cap": {
                "value": f"{cin}uF",
                "type": "X5R/X7R陶瓷",
            },
            "efficiency": f"{efficiency*100:.0f}%",
            "power_loss": f"{ploss:.2f}W",
            "thermal": self._thermal_warning(ploss, "buck"),
        }

    def calc_ldo_parameters(self, chip_name: str, vin: float, vout: float,
                           iout: float) -> Dict:
        """计算LDO电路参数"""
        if chip_name not in self.chips:
            raise ValueError(f"不支持的芯片: {chip_name}")

        chip = self.chips[chip_name]

        # 压差检查
        dropout = chip["dropout"]
        vdropout = vin - vout

        if vdropout < dropout:
            return {
                "chip": chip_name,
                "error": f"输入电压不足，压差{vdropout:.1f}V < 所需压差{dropout}V",
                "suggestion": f"需要VIN ≥ {vout + dropout:.1f}V",
            }

        # 功耗计算
        power_diss = vdropout * iout
        junction_temp = 25 + power_diss * 50  # 简化热阻估算

        # 输出电容
        cout = 10  # uF
        cout_esr_range = "0.1-10Ω"

        return {
            "chip": chip_name,
            "topology": "ldo",
            "input": {"vin": vin, "vdropout": f"{vdropout:.1f}V"},
            "output": {"vout": vout, "iout": iout},
            "power": {
                "dissipation": f"{power_diss:.2f}W",
                "junction_temp": f"~{junction_temp:.0f}°C (Ta=25°C)",
            },
            "output_cap": {
                "value": f"{cout}uF",
                "esr": cout_esr_range,
                "type": "钽电容或陶瓷",
            },
            "input_cap": {"value": "10uF"},
            "thermal": self._thermal_warning(power_diss),
            "efficiency": f"{vout/vin*100:.0f}%",
        }

    def _nearest_std_resistor(self, value: float) -> float:
        """最近标准电阻值"""
        e24 = [1.0, 1.1, 1.2, 1.3, 1.5, 1.6, 1.8, 2.0, 2.2, 2.4, 2.7, 3.0,
               3.3, 3.6, 3.9, 4.3, 4.7, 5.1, 5.6, 6.2, 6.8, 7.5, 8.2, 9.1]
        # 归一化到10-100范围
        decade = 0
        while value >= 10:
            value /= 10
            decade += 1
        while value < 1:
            value *= 10
            decade -= 1

        nearest = min(e24, key=lambda x: abs(x - value))
        result = nearest * (10 ** decade)
        return round(result, 2)

    def _nearest_std_inductor(self, value: float) -> float:
        """最近标准电感值"""
        std_values = [1.0, 1.5, 2.2, 3.3, 4.7, 6.8, 10, 15, 22, 33, 47]
        return min(std_values, key=lambda x: abs(x - value))

    def _thermal_warning(self, power: float, topology: str = "ldo") -> str:
        """热设计警告"""
        if power < 0.3:
            return "散热良好，无需特殊处理"
        elif power < 0.8:
            return "建议增加散热铜箔（≥25mm²）"
        else:
            if topology == "ldo":
                return "⚠️  LDO功耗较高，建议改用DCDC降压或增加散热片"
            return "⚠️  功耗较高，建议检查布局散热并增大铜箔面积"


def main():
    parser = argparse.ArgumentParser(description="电源电路参数计算器")
    parser.add_argument("--input", required=True,
                       help='需求描述，如"7.4V转5V 2A"或"5V转3.3V 500mA LDO"')
    parser.add_argument("--topology", choices=["buck", "ldo", "boost"],
                       help="电路拓扑（可选，自动判断）")
    parser.add_argument("--chip", help="指定芯片型号")
    parser.add_argument("--output", help="输出JSON文件路径")

    args = parser.parse_args()

    try:
        gen = PowerCircuitGenerator()

        # 解析需求
        req = gen.parse_requirement(args.input)
        if args.topology:
            req["topology"] = args.topology

        print(f"\n📋 需求解析:")
        print(f"  输入电压: {req['vin']}V")
        print(f"  输出电压: {req['vout']}V")
        print(f"  输出电流: {req['iout']}A")
        print(f"  拓扑: {req['topology']}")

        if not req["vin"] or not req["vout"]:
            print("✗ 错误: 无法解析输入/输出电压")
            return 1

        # 推荐芯片
        suitable = gen.recommend_chip(req["vin"], req["vout"], req["iout"],
                                     req["topology"])

        if not suitable:
            print(f"\n✗ 未找到合适的{req['topology']}芯片")
            return 1

        print(f"\n✓ 推荐芯片 (Top 3):")
        for i, chip in enumerate(suitable[:3], 1):
            if req["topology"] == "buck":
                print(f"  {i}. {chip['chip']} - 效率{chip['efficiency']}")
            else:
                print(f"  {i}. {chip['chip']} - 功耗{chip['power_dissipation']}")

        # 选择芯片
        chip_name = args.chip if args.chip else suitable[0]["chip"]

        # 计算参数
        if req["topology"] == "buck":
            result = gen.calc_buck_parameters(chip_name, req["vin"], req["vout"],
                                             req["iout"])
        else:
            result = gen.calc_ldo_parameters(chip_name, req["vin"], req["vout"],
                                            req["iout"])

        # 输出结果
        print(f"\n🔌 {chip_name} 外围参数计算结果:")
        print(json.dumps(result, ensure_ascii=False, indent=2))

        # 保存到文件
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
