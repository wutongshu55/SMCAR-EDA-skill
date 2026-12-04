#!/usr/bin/env python3
"""一键分析：工程(.eprj3 文件/目录) 或 网表+BOM → 综合报告(report.md) + 协同头文件(pin_def.h)。

数据来源（与 easyeda 结合）：
  1) --project <工程.eprj3 或 工程目录>   # 用 easyeda-cli 真实打开并导出真实网表后审查（推荐）
  2) --project <解析后JSON>               # 兼容旧用法
  3) --netlist <file.net> [--bom <csv>]   # 嘉立创JSON网表 或 Protel网表
"""
import argparse
import os
import sys
import csv

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from netlist_parser import parse_netlist
from knowledge_loader import load_basic_parts, load_replace_map, load_mcu, load_rules
from bom_checker import check_bom
from pin_checker import check_pins
from electrical_checker import check_electrical
from pin_def_generator import gen_pin_def
from eda_source import (load_project, project_to_inputs, is_eprj3, export_netlist_via_cli)


def read_bom(path):
    if not path or not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def _issues_block(title, issues):
    out = ["## " + title, ""]
    if not issues:
        out.append("- ✅ 未发现问题")
    for it in issues:
        mark = "🔴 ERROR" if it.get("level") == "error" else "🟡 WARN"
        out.append("- %s %s" % (mark, it.get("message", "")))
    out.append("")
    return out


def build_report(source_label, args, parsed, bomres, pinres, eleres, header):
    allq = bomres["issues"] + pinres["issues"] + eleres["issues"]
    errs = [i for i in allq if i.get("level") == "error"]
    warns = [i for i in allq if i.get("level") != "error"]
    L = ["# 智能车硬件「排雷」与协同分析报告", ""]
    L.append("- 数据来源: `%s`" % source_label)
    L.append("- BOM: `%s`" % (args.bom or ("工程/网表内嵌" if (args.project or parsed.get("bom")) else "(未提供)")))
    L.append("- MCU 型号: **%s**" % args.mcu)
    L.append("- 元件数: %d，网络数: %d" % (
        len(parsed.get("components", [])), len(parsed.get("nets", []))))
    L.append("")
    L.append("## 总览")
    L.append("")
    L.append("| 级别 | 数量 |")
    L.append("|------|------|")
    L.append("| 🔴 ERROR | %d |" % len(errs))
    L.append("| 🟡 WARN | %d |" % len(warns))
    L.append("")
    L.append("BOM 合规：基础库 %d / 共 %d，非基础库 %d" %
             (bomres["basic"], bomres["total"], bomres["nonBasic"]))
    L.append("")
    L += _issues_block("一、BOM 基础库合规", bomres["issues"])
    L += _issues_block("二、MCU 引脚复用冲突", pinres["issues"])
    L += _issues_block("三、电气特性排雷", eleres["issues"])
    L += ["## 四、软硬件协同 pin_def.h", "", "```c", header.rstrip(), "```", ""]
    return "\n".join(L) + "\n"


def main():
    ap = argparse.ArgumentParser(description="智能车硬件排雷与协同 - 工程(.eprj3)/网表/BOM 审查")
    ap.add_argument("--project", help="嘉立创 .eprj3 工程文件或工程目录（用 easyeda-cli 真实导出网表）；或解析后 JSON")
    ap.add_argument("--netlist", help="嘉立创JSON网表 或 Protel .net")
    ap.add_argument("--bom", help="BOM .csv（可选，覆盖/补充）")
    ap.add_argument("--mcu", default="STM32F103C8", help="MCU 型号（见 knowledge/mcu_pins.json）")
    ap.add_argument("--out", default="report", help="输出目录")
    a = ap.parse_args()

    if a.project:
        if is_eprj3(a.project):
            npath = export_netlist_via_cli(a.project)
            parsed = parse_netlist(npath)
            bom = read_bom(a.bom) if a.bom else (parsed.get("bom") or [])
        else:
            parsed, bom_default = project_to_inputs(load_project(a.project))
            bom = read_bom(a.bom) if a.bom else bom_default
        source_label = a.project
    elif a.netlist:
        parsed = parse_netlist(a.netlist)
        bom = read_bom(a.bom) if a.bom else (parsed.get("bom") or [])
        source_label = a.netlist
    else:
        ap.error("请提供 --project 或 --netlist")

    if bom:
        bomres = check_bom(bom, load_basic_parts(), load_replace_map())
    else:
        bomres = {"issues": [{"level": "warn", "message": "未提供 BOM，跳过基础库检查"}],
                  "total": 0, "basic": 0, "nonBasic": 0}
    pinres = check_pins(parsed, a.mcu, load_rules(), load_mcu())
    eleres = check_electrical(parsed, bom, load_rules())

    os.makedirs(a.out, exist_ok=True)
    header = gen_pin_def(pinres["pinmap"], a.mcu)
    with open(os.path.join(a.out, "pin_def.h"), "w", encoding="utf-8") as f:
        f.write(header)
    report = build_report(source_label, a, parsed, bomres, pinres, eleres, header)
    with open(os.path.join(a.out, "report.md"), "w", encoding="utf-8") as f:
        f.write(report)

    allq = bomres["issues"] + pinres["issues"] + eleres["issues"]
    errs = [i for i in allq if i.get("level") == "error"]
    warns = [i for i in allq if i.get("level") != "error"]
    print("分析完成：%d ERROR / %d WARN" % (len(errs), len(warns)))
    print("报告: %s" % os.path.join(a.out, "report.md"))
    print("头文件: %s" % os.path.join(a.out, "pin_def.h"))
    for it in allq:
        print("  [%s] %s" % (it.get("level", "warn").upper(), it.get("message", "")))
    return 0


if __name__ == "__main__":
    sys.exit(main())