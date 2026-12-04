#!/usr/bin/env python3
"""软硬件联调Debug助手 - 根据故障现象生成排查树"""

import json
import argparse
import sys
from pathlib import Path
from typing import Dict, List

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

# 故障排查知识库
FAULT_TREES = {
    "单片机一直复位": {
        "category": "电源/复位",
        "steps": [
            {
                "step": 1,
                "title": "电源电压检查（最常见原因）",
                "actions": [
                    "万用表测VDD电压：应为3.3V±0.3V",
                    "示波器测电源纹波：应 < 100mV",
                ],
                "if_fail": {
                    "< 3.0V": "检查LDO/DCDC输出，测AMS1117 OUT脚；检查输入电压是否足够",
                    "纹波大": "增加去耦电容（每个VDD脚100nF + 整板10uF）",
                    "电压正常但仍复位": "进入第2步",
                },
            },
            {
                "step": 2,
                "title": "复位电路检查",
                "actions": [
                    "测RESET引脚电压：上电后应为高电平",
                    "手动拉高RESET脚，看是否还复位",
                ],
                "if_fail": {
                    "一直低电平": "检查复位芯片(MAX809)输入；检查复位按钮是否卡住；检查RESET走线对地阻抗",
                    "手动拉高正常": "复位芯片损坏或阈值不对，更换",
                },
            },
            {
                "step": 3,
                "title": "看门狗检查",
                "actions": [
                    "确认代码是否使能了独立看门狗(IWDG)",
                    "临时禁用看门狗测试",
                ],
                "if_fail": {
                    "禁用后正常": "主循环有阻塞（如等待I2C/UART超时未处理），补全喂狗逻辑",
                },
            },
            {
                "step": 4,
                "title": "晶振起振检查",
                "actions": [
                    "示波器测晶振输出脚波形",
                    "正常应有稳定振荡波形",
                ],
                "if_fail": {
                    "无波形": "检查晶振负载电容（通常22pF）；检查晶振焊接",
                    "幅度小(<0.5Vpp)": "晶振驱动能力不足，降低负载电容或换晶振",
                },
            },
            {
                "step": 5,
                "title": "调试口占用检查",
                "actions": [
                    "确认SWDIO/SWCLK(P3.0/P3.1)是否被复用为其他功能",
                ],
                "if_fail": {
                    "被复用为PWM/IO": "改用其他引脚，保留调试口；运行 pin_conflict_checker.py 自检",
                },
            },
            {
                "step": 6,
                "title": "大电流走线干扰检查",
                "actions": [
                    "电机启动瞬间观察是否复位",
                    "检查电源走线是否与电机大电流共地路径",
                ],
                "if_fail": {
                    "电机启动时复位": "地线共阻抗干扰，加粗电源地线；电机驱动单独供电或加大容量电容",
                },
            },
        ],
    },
    "无输出/无波形": {
        "category": "信号链路",
        "steps": [
            {
                "step": 1,
                "title": "确认输出引脚配置",
                "actions": [
                    "检查GPIO是否配置为输出模式",
                    "检查是否误配置为复用功能",
                ],
            },
            {
                "step": 2,
                "title": "硬件连接检查",
                "actions": [
                    "测输出引脚到负载的通断",
                    "检查是否有虚焊",
                ],
            },
            {
                "step": 3,
                "title": "供电检查",
                "actions": [
                    "检查负载供电是否正常",
                ],
            },
        ],
    },
    "ADC读数异常": {
        "category": "模拟电路",
        "steps": [
            {
                "step": 1,
                "title": "基准电压检查",
                "actions": [
                    "测VREF引脚电压",
                    "检查ADC参考电压是否稳定",
                ],
            },
            {
                "step": 2,
                "title": "输入信号检查",
                "actions": [
                    "测ADC输入引脚电压（用万用表）",
                    "对比MCU读到的数值",
                ],
                "if_fail": {
                    "引脚电压正常但读数错": "检查ADC采样时间配置；输入阻抗是否>10kΩ（需加运放跟随）",
                    "引脚电压异常": "检查前级信号调理电路；检查是否有分压电阻计算错误",
                },
            },
            {
                "step": 3,
                "title": "引脚复用检查",
                "actions": [
                    "确认ADC引脚没有被复用为PWM或晶振",
                ],
                "if_fail": {
                    "被复用": "运行 pin_conflict_checker.py，更换到纯ADC引脚",
                },
            },
            {
                "step": 4,
                "title": "噪声干扰检查",
                "actions": [
                    "输入接地测读数是否为0",
                    "输入接VREF测读数是否满量程",
                ],
                "if_fail": {
                    "接地不为0": "噪声干扰，缩短走线；软件做多次采样滤波",
                },
            },
        ],
    },
    "I2C通信失败": {
        "category": "通信接口",
        "steps": [
            {
                "step": 1,
                "title": "上拉电阻检查",
                "actions": [
                    "确认SDA/SCL有4.7kΩ上拉到VCC",
                    "测空闲时SDA/SCL应为高电平",
                ],
            },
            {
                "step": 2,
                "title": "地址检查",
                "actions": [
                    "扫描I2C总线，确认从机地址",
                    "检查7位/8位地址混淆",
                ],
            },
            {
                "step": 3,
                "title": "速率检查",
                "actions": [
                    "降低I2C速率到100kHz测试",
                    "过长走线导致电容增大",
                ],
            },
            {
                "step": 4,
                "title": "电源检查",
                "actions": [
                    "确认从设备供电正常",
                    "检查上电时序",
                ],
            },
        ],
    },
    "电机不转/异常发热": {
        "category": "功率驱动",
        "steps": [
            {
                "step": 1,
                "title": "驱动供电检查",
                "actions": [
                    "测电机驱动芯片VM电压",
                    "确认电机额定电压与驱动电压匹配",
                ],
            },
            {
                "step": 2,
                "title": "控制信号检查",
                "actions": [
                    "示波器测PWM输出波形",
                    "确认使能引脚(EN)已拉高",
                    "确认方向引脚已配置",
                ],
            },
            {
                "step": 3,
                "title": "过流保护检查",
                "actions": [
                    "检查驱动芯片是否进入过流保护",
                    "电机是否堵转",
                ],
                "if_fail": {
                    "发热严重": "立即断电！检查电机堵转、驱动电流设置、散热；确认未短路",
                },
            },
            {
                "step": 4,
                "title": "自举电容检查",
                "actions": [
                    "检查高侧驱动自举电容是否焊好",
                ],
            },
        ],
    },
}


class DebugAssistant:
    """故障排查助手"""

    def __init__(self, project: Dict):
        self.project = project

    def get_available_faults(self) -> List[str]:
        return list(FAULT_TREES.keys())

    def generate_tree(self, symptom: str) -> str:
        """生成故障排查树"""
        if symptom not in FAULT_TREES:
            return (
                f"暂无 '{symptom}' 的专用排查树\n\n"
                f"支持的故障类型：\n" +
                "\n".join(f"- {f}" for f in self.get_available_faults())
            )

        tree = FAULT_TREES[symptom]
        out = []
        out.append(f"# 故障排查树：{symptom}\n")
        out.append(f"**类别**: {tree['category']}")
        out.append(f"**工程**: {self.project.get('project_name', '未命名')}\n")

        # 结合工程信息的硬件提示
        out.append("## 排查步骤\n")

        for step in tree["steps"]:
            out.append(f"### 步骤 {step['step']}：{step['title']}")
            for action in step.get("actions", []):
                out.append(f"- [ ] {action}")

            if "if_fail" in step:
                out.append("\n  **结果分析**：")
                for condition, remedy in step["if_fail"].items():
                    out.append(f"  - 若 {condition} → {remedy}")
            out.append("")

        # 硬件相关的额外提示
        out.append("## 硬件层通用检查项")
        out.append("- 去耦电容：每个IC电源脚应有100nF，主电源10uF")
        out.append("- 大电流走线：电机/驱动走线应加粗，与信号地单点连接")
        out.append("- 运行 pin_conflict_checker.py 排查引脚复用问题")
        out.append("- 运行 bom_dfm_checker.py --generate-power-on-checklist 生成静态测试清单")

        return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description="软硬件联调Debug助手")
    parser.add_argument("--project", required=True, help="解析后的工程JSON文件")
    parser.add_argument("--symptom", required=True, help="故障现象（如'单片机一直复位'）")
    parser.add_argument("--list", action="store_true", help="列出支持的故障类型")
    parser.add_argument("--output", help="输出Markdown文件路径")

    args = parser.parse_args()

    try:
        with open(args.project, "r", encoding="utf-8") as f:
            parsed = json.load(f)

        assistant = DebugAssistant(parsed)

        if args.list:
            print("支持的故障类型：")
            for f in assistant.get_available_faults():
                print(f"- {f}")
            return 0

        output = assistant.generate_tree(args.symptom)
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
