#!/usr/bin/env python3
"""eprj3工程文件解析器 - 提取原理图元件、网络和MCU引脚分配"""

import json
import os
import sys
import argparse
from pathlib import Path
from typing import Dict, List, Optional

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


class Eprj3Parser:
    """解析嘉立创EDA .eprj3工程文件"""

    def __init__(self, project_path: str):
        self.project_path = Path(project_path)
        self.parsed = {
            "project_name": "",
            "schematics": [],
            "components": [],
            "nets": [],
            "mcu_pins": [],
        }

    def parse(self) -> Dict:
        """解析工程文件，返回结构化数据"""
        if not self.project_path.exists():
            raise FileNotFoundError(f"工程文件不存在: {self.project_path}")

        # .eprj3是文件夹
        if self.project_path.is_dir():
            self.parsed["project_name"] = self.project_path.name
            self._parse_directory()
        else:
            # .eprj3单文件（压缩包）
            self.parsed["project_name"] = self.project_path.stem
            self._parse_file()

        return self.parsed

    def _parse_directory(self):
        """解析文件夹形式的.eprj3"""
        # 查找原理图文件 (.esch2)
        sch_files = list(self.project_path.rglob("*.esch2"))
        for sch_file in sch_files:
            self._parse_schematic(sch_file)

        # 查找工程配置
        project_config = self.project_path / "project.json"
        if project_config.exists():
            with open(project_config, "r", encoding="utf-8") as f:
                config = json.load(f)
                self.parsed["project_name"] = config.get("name", self.project_path.name)

    def _parse_file(self):
        """解析单文件形式的.eprj3（JSON或压缩包）"""
        try:
            with open(self.project_path, "r", encoding="utf-8") as f:
                data = json.load(f)
                self._extract_from_json(data)
        except json.JSONDecodeError:
            # 可能是压缩包，需要解压
            print(f"警告: {self.project_path} 可能是压缩包，需要先解压")
            print("请使用嘉立创EDA打开工程，或手动解压为文件夹")

    def _parse_schematic(self, sch_file: Path):
        """解析原理图文件"""
        try:
            with open(sch_file, "r", encoding="utf-8") as f:
                sch_data = json.load(f)

            schematic = {
                "file": str(sch_file),
                "name": sch_file.stem,
                "components": [],
                "nets": [],
            }

            # 提取元件
            if "components" in sch_data:
                for comp in sch_data["components"]:
                    component = self._extract_component(comp)
                    if component:
                        schematic["components"].append(component)
                        self.parsed["components"].append(component)

            # 提取网络
            if "nets" in sch_data:
                for net in sch_data["nets"]:
                    net_info = self._extract_net(net)
                    if net_info:
                        schematic["nets"].append(net_info)
                        self.parsed["nets"].append(net_info)

            self.parsed["schematics"].append(schematic)

        except json.JSONDecodeError as e:
            print(f"警告: 解析原理图文件失败 {sch_file}: {e}")

    def _extract_component(self, comp: Dict) -> Optional[Dict]:
        """提取元件信息"""
        return {
            "id": comp.get("id", ""),
            "designator": comp.get("designator", ""),
            "name": comp.get("name", ""),
            "value": comp.get("value", ""),
            "footprint": comp.get("footprint", ""),
            "lib_id": comp.get("libId", ""),
            "pins": comp.get("pins", []),
            "properties": comp.get("properties", {}),
        }

    def _extract_net(self, net: Dict) -> Optional[Dict]:
        """提取网络信息"""
        return {
            "id": net.get("id", ""),
            "name": net.get("name", ""),
            "pins": net.get("pins", []),
            "type": net.get("type", "signal"),
        }

    def _extract_from_json(self, data: Dict):
        """从JSON数据提取信息"""
        if "components" in data:
            self.parsed["components"] = [self._extract_component(c) for c in data["components"]]
        if "nets" in data:
            self.parsed["nets"] = [self._extract_net(n) for n in data["nets"]]

    def find_mcu(self, mcu_type: Optional[str] = None) -> List[Dict]:
        """查找MCU元件"""
        mcus = []
        for comp in self.parsed["components"]:
            designator = comp.get("designator", "").upper()
            name = comp.get("name", "").upper()
            value = comp.get("value", "").upper()

            # 常见MCU关键词
            mcu_keywords = ["STC", "STM32", "TC2", "TC3", "GD32", "MCU", "U1"]

            if mcu_type:
                if mcu_type.upper() in name or mcu_type.upper() in value:
                    mcus.append(comp)
            else:
                if any(kw in name or kw in value for kw in mcu_keywords):
                    mcus.append(comp)

        return mcus

    def extract_mcu_pins(self, mcu: Dict) -> List[Dict]:
        """提取MCU的引脚分配"""
        pins = []
        for pin in mcu.get("pins", []):
            pin_info = {
                "pin_number": pin.get("number", ""),
                "pin_name": pin.get("name", ""),
                "net": pin.get("net", ""),
                "type": pin.get("type", ""),
            }
            pins.append(pin_info)

        self.parsed["mcu_pins"] = pins
        return pins


def main():
    parser = argparse.ArgumentParser(description="解析嘉立创EDA .eprj3工程文件")
    parser.add_argument("--project", required=True, help=".eprj3工程文件或文件夹路径")
    parser.add_argument("--output", help="输出JSON文件路径")
    parser.add_argument("--extract", choices=["all", "components", "nets", "mcu"],
                       default="all", help="提取内容")
    parser.add_argument("--mcu", help="指定MCU型号（如STC32G）")

    args = parser.parse_args()

    try:
        parser_obj = Eprj3Parser(args.project)
        parsed = parser_obj.parse()

        # 查找MCU
        mcus = parser_obj.find_mcu(args.mcu)
        if mcus:
            print(f"✓ 找到 {len(mcus)} 个MCU")
            for mcu in mcus:
                print(f"  - {mcu['designator']}: {mcu['name']}")
                pins = parser_obj.extract_mcu_pins(mcu)
                print(f"    引脚数: {len(pins)}")

        # 输出结果
        if args.output:
            output_path = Path(args.output)
            output_path.parent.mkdir(parents=True, exist_ok=True)
            with open(output_path, "w", encoding="utf-8") as f:
                json.dump(parsed, f, ensure_ascii=False, indent=2)
            print(f"\n✓ 解析结果已保存到: {output_path}")
        else:
            print("\n解析结果:")
            print(json.dumps(parsed, ensure_ascii=False, indent=2))

        return 0

    except Exception as e:
        print(f"✗ 错误: {e}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
