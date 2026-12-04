#!/usr/bin/env python3
"""引脚映射表生成器 - 为软件工程师生成引脚映射文档和C头文件"""

import json
import argparse
import sys
from pathlib import Path
from typing import Dict, List

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class PinMappingGenerator:
    """引脚映射表生成器"""

    def __init__(self, parsed_project: Dict, mcu_type: str):
        self.project = parsed_project
        self.mcu_type = mcu_type
        self.mcu = self._find_mcu()

    def _find_mcu(self) -> Dict:
        """查找MCU元件"""
        for comp in self.project.get("components", []):
            if self.mcu_type.upper() in comp.get("name", "").upper():
                return comp
        return {}

    def generate_markdown(self) -> str:
        """生成Markdown引脚映射表"""
        if not self.mcu:
            return f"# 未找到MCU {self.mcu_type}"

        pins = self.mcu.get("pins", [])
        md = []
        md.append(f"# {self.mcu_type} 引脚映射表\n")
        md.append(f"**工程**: {self.project.get('project_name', '未命名')}")
        md.append(f"**主控**: {self.mcu.get('name', '')} ({self.mcu.get('footprint', '')})")
        md.append(f"**引脚数**: {len(pins)}\n")

        # 按功能分类
        power_pins = []
        debug_pins = []
        io_pins = []

        for pin in pins:
            name = pin.get("name", "").upper()
            func = pin.get("function", "").upper()
            if any(p in name for p in ["VDD", "VSS", "VCC", "GND"]) or func == "POWER":
                power_pins.append(pin)
            elif any(k in func for k in ["SWD", "SWIO", "SWCK", "RESET"]):
                debug_pins.append(pin)
            else:
                io_pins.append(pin)

        # 电源引脚
        if power_pins:
            md.append("## 电源引脚\n")
            md.append("| MCU引脚 | 网络 | 功能 |")
            md.append("|---------|------|------|")
            for pin in power_pins:
                md.append(f"| {pin.get('name','')} | {pin.get('net','')} | {pin.get('function','')} |")
            md.append("")

        # 调试引脚
        if debug_pins:
            md.append("## 调试接口\n")
            md.append("| MCU引脚 | 网络 | 功能 | 备注 |")
            md.append("|---------|------|------|------|")
            for pin in debug_pins:
                note = "勿复用为普通IO" if "SW" in pin.get("function","").upper() else ""
                md.append(f"| {pin.get('name','')} | {pin.get('net','')} | {pin.get('function','')} | {note} |")
            md.append("")

        # IO引脚
        if io_pins:
            md.append("## 外设引脚\n")
            md.append("| MCU引脚 | 网络 | 功能 | 信号类型 |")
            md.append("|---------|------|------|----------|")
            for pin in io_pins:
                func = pin.get("function", "")
                sig_type = self._signal_type(func)
                md.append(f"| {pin.get('name','')} | {pin.get('net','')} | {func} | {sig_type} |")
            md.append("")

        # 软件使用建议
        md.append("## 软件使用建议\n")
        md.append("1. **调试口**: SWDIO/SWCLK 不可复用为普通IO，否则无法下载")
        md.append("2. **模拟引脚**: ADC引脚输入阻抗要求 < 10kΩ，必要时加运放跟随")
        md.append("3. **PWM引脚**: 电机控制PWM频率建议 16-20kHz（避开人耳听觉范围）")
        md.append("4. **I2C引脚**: 需上拉电阻4.7kΩ，总线长度过长时降低速率")
        md.append("")

        return "\n".join(md)

    def generate_c_header(self) -> str:
        """生成C头文件引脚宏定义"""
        if not self.mcu:
            return f"/* 未找到MCU {self.mcu_type} */"

        pins = self.mcu.get("pins", [])
        header = []
        header.append(f"/* {self.mcu_type} 引脚定义 - 自动生成 */")
        header.append(f"/* 工程: {self.project.get('project_name', '')} */")
        header.append(f"/* 生成时间: 由smartcar-hw-agent生成 */\n")
        header.append("#ifndef PIN_DEFS_H")
        header.append("#define PIN_DEFS_H\n")

        # 按网络名生成宏
        for pin in pins:
            net = pin.get("net", "")
            pin_name = pin.get("name", "")
            func = pin.get("function", "")

            if not net or any(k in pin_name.upper() for k in ["VDD", "VSS", "VCC", "GND"]):
                continue

            # 生成宏名
            macro_name = net.upper().replace(" ", "_").replace("-", "_")
            header.append(f"/* {func} */")
            header.append(f"#define PIN_{macro_name}  \"{pin_name}\"")

        header.append("\n#endif /* PIN_DEFS_H */")
        return "\n".join(header)

    def _signal_type(self, func: str) -> str:
        """判断信号类型"""
        func_upper = func.upper()
        if "ADC" in func_upper:
            return "模拟输入"
        elif "PWM" in func_upper:
            return "PWM输出"
        elif any(k in func_upper for k in ["UART", "TX", "RX"]):
            return "串口"
        elif "I2C" in func_upper or "SDA" in func_upper or "SCL" in func_upper:
            return "I2C"
        elif "SPI" in func_upper:
            return "SPI"
        elif "INT" in func_upper:
            return "外部中断"
        elif "XTAL" in func_upper:
            return "晶振"
        else:
            return "数字IO"


def main():
    parser = argparse.ArgumentParser(description="引脚映射表生成器")
    parser.add_argument("--project", required=True, help="解析后的工程JSON文件")
    parser.add_argument("--mcu", required=True, help="MCU型号")
    parser.add_argument("--format", choices=["markdown", "c_header"],
                       default="markdown", help="输出格式")
    parser.add_argument("--output", help="输出文件路径")

    args = parser.parse_args()

    try:
        with open(args.project, "r", encoding="utf-8") as f:
            parsed = json.load(f)

        gen = PinMappingGenerator(parsed, args.mcu)

        if args.format == "c_header":
            output = gen.generate_c_header()
        else:
            output = gen.generate_markdown()

        print(output)

        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                f.write(output)
            print(f"\n✓ 已保存到: {output_path}")

        return 0

    except Exception as e:
        print(f"✗ 错误: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        return 1


if __name__ == "__main__":
    sys.exit(main())
