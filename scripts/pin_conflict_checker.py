#!/usr/bin/env python3
"""MCU引脚资源冲突检测器 - 智能车常用MCU的引脚复用冲突检查"""

import json
import argparse
import sys
from pathlib import Path
from typing import Dict, List, Tuple

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# MCU引脚复用知识库（简化版，实际应从数据手册导入）
MCU_DATABASE = {
    "STC32G": {
        "package": "LQFP44",
        "pins": {
            "P0.0": {"functions": ["GPIO", "ADC0"], "conflicts": []},
            "P0.1": {"functions": ["GPIO", "ADC1"], "conflicts": []},
            "P0.2": {"functions": ["GPIO", "ADC2"], "conflicts": []},
            "P0.3": {"functions": ["GPIO", "ADC3"], "conflicts": []},
            "P0.4": {"functions": ["GPIO", "ADC4"], "conflicts": []},
            "P0.5": {"functions": ["GPIO", "ADC5"], "conflicts": []},
            "P0.6": {"functions": ["GPIO", "ADC6"], "conflicts": []},
            "P0.7": {"functions": ["GPIO", "ADC7"], "conflicts": []},
            "P1.0": {"functions": ["GPIO", "XTAL_IN", "PWM0"], "conflicts": ["XTAL_IN", "PWM"]},
            "P1.1": {"functions": ["GPIO", "XTAL_OUT", "PWM1"], "conflicts": ["XTAL_OUT", "PWM"]},
            "P1.2": {"functions": ["GPIO", "PWM2"], "conflicts": ["PWM"]},
            "P1.3": {"functions": ["GPIO", "PWM3"], "conflicts": ["PWM"]},
            "P1.4": {"functions": ["GPIO", "PWM4"], "conflicts": ["PWM"]},
            "P1.5": {"functions": ["GPIO", "I2C_SDA", "PWM5"], "conflicts": ["I2C", "PWM"]},
            "P1.6": {"functions": ["GPIO", "I2C_SCL", "PWM6"], "conflicts": ["I2C", "PWM"]},
            "P1.7": {"functions": ["GPIO", "PWM7"], "conflicts": ["PWM"]},
            "P2.0": {"functions": ["GPIO", "PWM0_ALT"], "conflicts": []},
            "P2.1": {"functions": ["GPIO", "PWM1_ALT"], "conflicts": []},
            "P2.2": {"functions": ["GPIO", "PWM2_ALT"], "conflicts": []},
            "P2.3": {"functions": ["GPIO", "PWM3_ALT"], "conflicts": []},
            "P3.0": {"functions": ["GPIO", "SWDIO", "UART_TX"], "conflicts": ["SWD", "UART"]},
            "P3.1": {"functions": ["GPIO", "SWCLK", "UART_RX"], "conflicts": ["SWD", "UART"]},
            "P3.2": {"functions": ["GPIO", "RESET", "INT0"], "conflicts": ["RESET"]},
            "P3.3": {"functions": ["GPIO", "INT1"], "conflicts": []},
        },
        "recommendations": {
            "ADC": ["P0.0", "P0.1", "P0.2", "P0.3", "P0.4"],
            "PWM": ["P2.0", "P2.1", "P2.2", "P2.3"],
            "I2C": ["P1.5", "P1.6"],
            "UART": ["P3.6", "P3.7"],
            "XTAL": ["P1.0", "P1.1"],
        }
    },
    "STM32F103": {
        "package": "LQFP48",
        "pins": {
            "PA0": {"functions": ["GPIO", "ADC0", "TIM2_CH1", "USART2_CTS"], "conflicts": ["TIM", "USART"]},
            "PA1": {"functions": ["GPIO", "ADC1", "TIM2_CH2", "USART2_RTS"], "conflicts": ["TIM", "USART"]},
            "PA2": {"functions": ["GPIO", "ADC2", "TIM2_CH3", "USART2_TX"], "conflicts": ["TIM", "USART"]},
            "PA3": {"functions": ["GPIO", "ADC3", "TIM2_CH4", "USART2_RX"], "conflicts": ["TIM", "USART"]},
            "PA4": {"functions": ["GPIO", "ADC4", "SPI1_NSS", "DAC_OUT1"], "conflicts": ["SPI", "DAC"]},
            "PA5": {"functions": ["GPIO", "ADC5", "SPI1_SCK", "DAC_OUT2"], "conflicts": ["SPI", "DAC"]},
            "PA6": {"functions": ["GPIO", "ADC6", "SPI1_MISO", "TIM3_CH1"], "conflicts": ["SPI", "TIM"]},
            "PA7": {"functions": ["GPIO", "ADC7", "SPI1_MOSI", "TIM3_CH2"], "conflicts": ["SPI", "TIM"]},
            "PB0": {"functions": ["GPIO", "ADC8", "TIM3_CH3"], "conflicts": ["TIM"]},
            "PB1": {"functions": ["GPIO", "ADC9", "TIM3_CH4"], "conflicts": ["TIM"]},
            "PC13": {"functions": ["GPIO", "TAMPER", "OUT_PP"], "conflicts": []},
            "PC14": {"functions": ["GPIO", "OSC32_IN"], "conflicts": ["OSC32"]},
            "PC15": {"functions": ["GPIO", "OSC32_OUT"], "conflicts": ["OSC32"]},
            "PD0": {"functions": ["GPIO", "OSC_IN"], "conflicts": ["OSC"]},
            "PD1": {"functions": ["GPIO", "OSC_OUT"], "conflicts": ["OSC"]},
        },
        "recommendations": {
            "ADC": ["PA0", "PA1", "PA2", "PA3", "PA4", "PB0", "PB1"],
            "PWM": ["PA0", "PA1", "PA2", "PA3", "PA6", "PA7", "PB0", "PB1"],
            "SPI": ["PA4", "PA5", "PA6", "PA7"],
            "I2C": ["PB6", "PB7", "PB8", "PB9"],
            "USART": ["PA2", "PA3", "PA9", "PA10"],
            "XTAL": ["PD0", "PD1"],
        }
    },
}


class PinConflictChecker:
    """MCU引脚冲突检测器"""

    def __init__(self, mcu_type: str):
        self.mcu_type = mcu_type.upper()
        if self.mcu_type not in MCU_DATABASE:
            raise ValueError(f"不支持的MCU型号: {mcu_type}，支持: {list(MCU_DATABASE.keys())}")
        self.mcu_db = MCU_DATABASE[self.mcu_type]

    def check_conflicts(self, pin_assignments: List[Dict]) -> List[Dict]:
        """检查引脚分配冲突

        Args:
            pin_assignments: 引脚分配列表，格式:
                [{"pin": "P1.0", "function": "XTAL_IN"}, {"pin": "P1.0", "function": "ADC0"}]

        Returns:
            冲突列表，每个冲突包含级别、描述、建议
        """
        conflicts = []

        # 1. 检测同一引脚被分配多个互斥功能
        pin_usage = {}
        for assignment in pin_assignments:
            pin = assignment.get("pin", "")
            func = assignment.get("function", "")

            if pin not in pin_usage:
                pin_usage[pin] = []
            pin_usage[pin].append(func)

        # 检查每个引脚的使用情况
        for pin, functions in pin_usage.items():
            if pin not in self.mcu_db["pins"]:
                continue

            pin_info = self.mcu_db["pins"][pin]
            conflicts_list = pin_info.get("conflicts", [])

            # 检查是否有冲突功能
            for conflict_type in conflicts_list:
                used_conflict_funcs = [f for f in functions if conflict_type in f.upper()]
                if len(used_conflict_funcs) > 1:
                    conflicts.append({
                        "level": "ERROR",
                        "pin": pin,
                        "type": "MULTI_FUNCTION_CONFLICT",
                        "message": f"{pin} 被分配了多个冲突功能: {', '.join(functions)}",
                        "suggestion": self._get_suggestion(pin, functions),
                    })

            # 特殊检查：ADC与晶振复用
            if "XTAL" in " ".join(functions).upper() and "ADC" in " ".join(functions).upper():
                conflicts.append({
                    "level": "ERROR",
                    "pin": pin,
                    "type": "ADC_XTAL_CONFLICT",
                    "message": f"{pin}: ADC通道与外部晶振复用",
                    "suggestion": self._get_adc_alternative(pin),
                })

            # 特殊检查：ADC与PWM复用
            if "PWM" in " ".join(functions).upper() and "ADC" in " ".join(functions).upper():
                conflicts.append({
                    "level": "WARNING",
                    "pin": pin,
                    "type": "ADC_PWM_CONFLICT",
                    "message": f"{pin}: ADC通道与高频PWM复用，可能引入噪声",
                    "suggestion": self._get_adc_alternative(pin),
                })

        # 2. 检测调试口被占用
        debug_pins = [pin for pin, info in self.mcu_db["pins"].items()
                     if "SWD" in info.get("conflicts", [])]
        for assignment in pin_assignments:
            pin = assignment.get("pin", "")
            func = assignment.get("function", "")
            if pin in debug_pins and "PWM" in func.upper():
                conflicts.append({
                    "level": "ERROR",
                    "pin": pin,
                    "type": "DEBUG_PORT_CONFLICT",
                    "message": f"{pin}: 调试口被复用为{func}，将无法下载调试",
                    "suggestion": f"使用其他引脚作为{func}，保留{pin}用于调试",
                })

        # 3. 检测电源引脚误用
        power_pins = ["VDD", "VSS", "VCC", "GND", "AVDD", "AVSS"]
        for assignment in pin_assignments:
            pin = assignment.get("pin", "")
            net = assignment.get("net", "")
            if pin in self.mcu_db["pins"] and any(p in net.upper() for p in power_pins):
                # 检查是否是电源引脚被用作GPIO
                conflicts.append({
                    "level": "ERROR",
                    "pin": pin,
                    "type": "POWER_PIN_MISUSE",
                    "message": f"{pin}: 电源引脚被连接到{net}",
                    "suggestion": "电源引脚不能用作GPIO，请检查原理图",
                })

        return conflicts

    def _get_suggestion(self, pin: str, functions: List[str]) -> str:
        """获取冲突解决建议"""
        recommendations = self.mcu_db.get("recommendations", {})
        suggestions = []

        for func in functions:
            func_type = func.split("_")[0]  # 取功能类型
            if func_type in recommendations:
                alt_pins = [p for p in recommendations[func_type] if p != pin]
                if alt_pins:
                    suggestions.append(f"{func_type}可改用: {', '.join(alt_pins[:3])}")

        return "; ".join(suggestions) if suggestions else "请查阅数据手册选择替代引脚"

    def _get_adc_alternative(self, pin: str) -> str:
        """获取ADC替代引脚建议"""
        recommendations = self.mcu_db.get("recommendations", {})
        adc_pins = recommendations.get("ADC", [])
        alt_pins = [p for p in adc_pins if p != pin]
        return f"建议改用: {', '.join(alt_pins[:3])}" if alt_pins else "无可用替代ADC引脚"

    def generate_report(self, conflicts: List[Dict]) -> str:
        """生成冲突检测报告"""
        if not conflicts:
            return "✓ 未检测到引脚冲突"

        # 按级别排序
        level_order = {"ERROR": 0, "WARNING": 1, "INFO": 2}
        conflicts.sort(key=lambda x: level_order.get(x["level"], 99))

        report = []
        report.append(f"\n# 引脚冲突检测报告 - {self.mcu_type}\n")
        report.append(f"检测到 {len(conflicts)} 个冲突\n")

        for i, conflict in enumerate(conflicts, 1):
            icon = "❌" if conflict["level"] == "ERROR" else "⚠️" if conflict["level"] == "WARNING" else "ℹ️"
            report.append(f"\n## {icon} 冲突 {i}: {conflict['type']}")
            report.append(f"- **级别**: {conflict['level']}")
            report.append(f"- **引脚**: {conflict['pin']}")
            report.append(f"- **描述**: {conflict['message']}")
            report.append(f"- **建议**: {conflict['suggestion']}")

        return "\n".join(report)


def main():
    parser = argparse.ArgumentParser(description="MCU引脚冲突检测器")
    parser.add_argument("--project", required=True, help=".eprj3工程文件或解析后的JSON文件")
    parser.add_argument("--mcu", required=True, help="MCU型号（如STC32G, STM32F103）")
    parser.add_argument("--output", help="输出报告文件路径")
    parser.add_argument("--format", choices=["text", "json"], default="text", help="输出格式")

    args = parser.parse_args()

    try:
        # 加载工程数据
        project_path = Path(args.project)
        if project_path.suffix == ".json":
            # 已解析的JSON
            with open(project_path, "r", encoding="utf-8") as f:
                parsed = json.load(f)
        else:
            # .eprj3文件，先解析
            from eprj3_parser import Eprj3Parser
            parser_obj = Eprj3Parser(args.project)
            parsed = parser_obj.parse()

        # 提取MCU引脚分配
        pin_assignments = []
        for comp in parsed.get("components", []):
            if args.mcu.upper() in comp.get("name", "").upper():
                for pin in comp.get("pins", []):
                    pin_assignments.append({
                        "pin": pin.get("name", ""),
                        "function": pin.get("function", ""),
                        "net": pin.get("net", ""),
                    })

        if not pin_assignments:
            print(f"⚠️  未找到MCU {args.mcu} 的引脚分配")
            return 1

        print(f"✓ 找到 {len(pin_assignments)} 个引脚分配")

        # 检测冲突
        checker = PinConflictChecker(args.mcu)
        conflicts = checker.check_conflicts(pin_assignments)

        # 输出报告
        if args.format == "json":
            report_data = {
                "mcu": args.mcu,
                "total_pins": len(pin_assignments),
                "conflicts": conflicts,
                "summary": {
                    "error": sum(1 for c in conflicts if c["level"] == "ERROR"),
                    "warning": sum(1 for c in conflicts if c["level"] == "WARNING"),
                    "info": sum(1 for c in conflicts if c["level"] == "INFO"),
                }
            }
            output = json.dumps(report_data, ensure_ascii=False, indent=2)
        else:
            output = checker.generate_report(conflicts)

        print(output)

        # 保存到文件
        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(output)
            print(f"\n✓ 报告已保存到: {output_path}")

        # 返回错误码（有ERROR返回1）
        has_error = any(c["level"] == "ERROR" for c in conflicts)
        return 1 if has_error else 0

    except Exception as e:
        print(f"✗ 错误: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
