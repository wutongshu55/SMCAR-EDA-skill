#!/usr/bin/env python3
"""BOM DFM检查器 - 基础库匹配、封装极性检查、上电前静态测试清单生成"""

import json
import argparse
import sys
from pathlib import Path
from typing import Dict, List

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 嘉立创基础库常见封装（简化示例，实际应从官方API获取）
JLC_BASIC_PARTS = {
    "0402": {"basic": True, "fee": 0},
    "0603": {"basic": True, "fee": 0},
    "0805": {"basic": True, "fee": 0},
    "1206": {"basic": True, "fee": 0},
    "SOT-23": {"basic": True, "fee": 0},
    "SOT-23-6": {"basic": True, "fee": 0},
    "SOT-223": {"basic": True, "fee": 0},
    "SOIC-8": {"basic": True, "fee": 0},
    "MSOP-8": {"basic": False, "fee": 30},
    "SOP-8": {"basic": True, "fee": 0},
    "LQFP44": {"basic": True, "fee": 0},
    "LQFP48": {"basic": True, "fee": 0},
    "HTSSOP-16": {"basic": False, "fee": 50},
    "QFN-16": {"basic": False, "fee": 40},
}

# 极性元件（需检查丝印方向）
POLARITY_PARTS = {
    "OLED": {"pins": ["GND", "VCC", "SCL", "SDA"], "risk": "电源接反烧屏"},
    "电源座": {"pins": ["VIN", "GND"], "risk": "正负接反烧板"},
    "电解电容": {"pins": ["+", "-"], "risk": "接反爆浆"},
    "LED": {"pins": ["A", "K"], "risk": "接反不亮"},
    "MOS管": {"pins": ["G", "D", "S"], "risk": "接错不工作或烧毁"},
    "二极管": {"pins": ["A", "K"], "risk": "接反不整流"},
}


class BOMDFMChecker:
    """BOM DFM检查器"""

    def __init__(self, parsed_project: Dict):
        self.project = parsed_project
        self.components = parsed_project.get("components", [])

    def check_basic_lib(self) -> List[Dict]:
        """检查基础库匹配，计算贴片附加费"""
        issues = []
        total_fee = 0

        for comp in self.components:
            footprint = comp.get("footprint", "").upper()
            designator = comp.get("designator", "")
            name = comp.get("name", "")

            # 查找匹配的基础库信息
            part_info = None
            for std_fp, info in JLC_BASIC_PARTS.items():
                if std_fp.upper() in footprint:
                    part_info = info
                    break

            if part_info is None:
                issues.append({
                    "level": "WARNING",
                    "designator": designator,
                    "component": name,
                    "footprint": footprint,
                    "issue": f"封装 '{footprint}' 未在基础库中找到，可能产生贴片附加费",
                    "fee": 30,  # 估算附加费
                })
                total_fee += 30
            elif not part_info["basic"]:
                fee = part_info["fee"]
                issues.append({
                    "level": "INFO",
                    "designator": designator,
                    "component": name,
                    "footprint": footprint,
                    "issue": f"封装 '{footprint}' 属于扩展库，贴片附加费约 {fee} 元",
                    "fee": fee,
                })
                total_fee += fee

        return issues, total_fee

    def check_polarity(self) -> List[Dict]:
        """检查极性元件方向"""
        issues = []

        for comp in self.components:
            name = comp.get("name", "").upper()
            value = comp.get("value", "").upper()
            designator = comp.get("designator", "")

            for polar_type, info in POLARITY_PARTS.items():
                if polar_type in name or polar_type in value:
                    issues.append({
                        "level": "WARNING",
                        "designator": designator,
                        "component": comp.get("name", ""),
                        "type": polar_type,
                        "pins": info["pins"],
                        "risk": info["risk"],
                        "check": f"请确认 {designator} 的丝印极性方向正确",
                    })
                    break

        return issues

    def generate_power_on_checklist(self) -> str:
        """生成上电前静态测试清单"""
        checklist = []
        checklist.append("# 上电前万用表静态测试清单\n")
        checklist.append(f"**工程**: {self.project.get('project_name', '未命名')}")
        checklist.append(f"**元件数量**: {len(self.components)}\n")

        checklist.append("## ⚠️  安全警告")
        checklist.append("- 首次上电务必使用可调电源，限流设置在 200mA")
        checklist.append("- 上电前必须完成以下所有静态测试")
        checklist.append("- 发现异常立即断电，切勿盲目上电\n")

        checklist.append("## 1. 电源网络短路检查")
        checklist.append("| 测量项 | 红表笔 | 黑表笔 | 预期电阻 | 实测 | 结果 |")
        checklist.append("|--------|--------|--------|----------|------|------|")
        checklist.append("| 电源对地 | 3V3 | GND | >100Ω | ___ | ☐ |")
        checklist.append("| 电源对地 | 5V | GND | >100Ω | ___ | ☐ |")
        checklist.append("| 电源对地 | VIN | GND | >50Ω | ___ | ☐ |")
        checklist.append("| 电源间 | 3V3 | 5V | >50Ω | ___ | ☐ |")
        checklist.append("")
        checklist.append("> 若电阻接近0Ω，说明存在短路，禁止上电！\n")

        checklist.append("## 2. 关键网络通断检查")
        checklist.append("| 测量项 | 测试点1 | 测试点2 | 预期 | 实测 | 结果 |")
        checklist.append("|--------|---------|---------|------|------|------|")
        checklist.append("| 调试口SWDIO | MCU_SWIO | 调试座 | 通(<1Ω) | ___ | ☐ |")
        checklist.append("| 调试口SWCLK | MCU_SWCK | 调试座 | 通(<1Ω) | ___ | ☐ |")
        checklist.append("| 复位 | MCU_RST | 复位芯片 | 通 | ___ | ☐ |")
        checklist.append("| 晶振 | MCU_XTAL_IN | 晶振 | 通 | ___ | ☐ |")
        checklist.append("")

        checklist.append("## 3. 极性元件方向确认")
        polarity_issues = self.check_polarity()
        if polarity_issues:
            checklist.append("| 元件 | 类型 | 引脚 | 检查方法 | 结果 |")
            checklist.append("|------|------|------|----------|------|")
            for issue in polarity_issues:
                pins = "/".join(issue["pins"])
                checklist.append(
                    f"| {issue['designator']} | {issue['type']} | {pins} | "
                    f"对照丝印确认方向 | ☐ |"
                )
        else:
            checklist.append("未检测到极性元件（请人工复核）")
        checklist.append("")

        checklist.append("## 4. 分级上电电压测试")
        checklist.append("| 测试点 | 预期电压 | 容差 | 实测 | 结果 |")
        checklist.append("|--------|----------|------|------|------|")
        checklist.append("| TP_VIN | 7.4V | ±0.5V | ___ | ☐ |")
        checklist.append("| TP_5V | 5.0V | ±0.2V | ___ | ☐ |")
        checklist.append("| TP_3V3 | 3.3V | ±0.1V | ___ | ☐ |")
        checklist.append("| MCU_VDD | 3.3V | ±0.1V | ___ | ☐ |")
        checklist.append("")
        checklist.append("> 按电压从高到低依次测量，前一级正常再测下一级\n")

        checklist.append("## 5. 上电后电流监测")
        checklist.append("- [ ] 整板静态电流：预期 < 100mA")
        checklist.append("- [ ] MCU运行电流：预期 20-50mA")
        checklist.append("- [ ] 电机驱动待机电流：预期 < 10mA")
        checklist.append("- 若电流突增或超过限流值，立即断电\n")

        checklist.append("## 6. 首次功能测试")
        checklist.append("- [ ] 连接调试器，能识别到MCU")
        checklist.append("- [ ] 下载测试程序成功")
        checklist.append("- [ ] 电源指示LED正常")
        checklist.append("- [ ] 测量晶振波形（示波器）")
        checklist.append("")

        return "\n".join(checklist)

    def generate_report(self) -> str:
        """生成完整DFM报告"""
        report = []
        report.append(f"# DFM检查报告 - {self.project.get('project_name', '未命名')}\n")

        # 基础库检查
        basic_issues, total_fee = self.check_basic_lib()
        report.append("## 1. 嘉立创基础库匹配检查\n")
        if basic_issues:
            report.append(f"发现 {len(basic_issues)} 个需注意的封装：\n")
            report.append("| 元件 | 封装 | 问题 | 附加费 |")
            report.append("|------|------|------|--------|")
            for issue in basic_issues:
                report.append(
                    f"| {issue['designator']} ({issue['component']}) | "
                    f"{issue['footprint']} | {issue['issue']} | {issue['fee']}元 |"
                )
            report.append(f"\n**预计贴片附加费合计**: {total_fee} 元")
            report.append("> 提示：改用基础库封装可节省贴片费用\n")
        else:
            report.append("✓ 所有元件均使用基础库封装\n")

        # 极性检查
        polarity_issues = self.check_polarity()
        report.append("## 2. 极性元件丝印检查\n")
        if polarity_issues:
            report.append(f"发现 {len(polarity_issues)} 个极性元件，请检查丝印方向：\n")
            for issue in polarity_issues:
                report.append(f"- **{issue['designator']}** ({issue['type']}): {issue['risk']}")
            report.append("")
        else:
            report.append("未检测到极性元件\n")

        return "\n".join(report)


def main():
    parser = argparse.ArgumentParser(description="BOM DFM检查器")
    parser.add_argument("--project", required=True, help="解析后的工程JSON文件")
    parser.add_argument("--output", help="输出报告文件路径")
    parser.add_argument("--generate-power-on-checklist", action="store_true",
                       help="生成上电前静态测试清单")
    parser.add_argument("--format", choices=["text", "json"], default="text")

    args = parser.parse_args()

    try:
        with open(args.project, "r", encoding="utf-8") as f:
            parsed = json.load(f)

        checker = BOMDFMChecker(parsed)

        if args.generate_power_on_checklist:
            output = checker.generate_power_on_checklist()
        else:
            output = checker.generate_report()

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
