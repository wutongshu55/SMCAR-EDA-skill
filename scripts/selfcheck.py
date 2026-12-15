#!/usr/bin/env python3
"""一键自检：真实逐个运行 skill 各功能，报告 PASS/FAIL（用于证明"确实可用"）。

用法：
  python scripts/selfcheck.py                       # 离线/内置用例（无需编辑器）
  python scripts/selfcheck.py --eprj3 "<工程.eprj3>"  # 追加真实 .eprj3 直读用例（需本机装嘉立创EDA专业版）
"""
import argparse
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def run(argv, timeout=180):
    try:
        r = subprocess.run(argv, cwd=ROOT, capture_output=True, text=True,
                           encoding="utf-8", errors="ignore", timeout=timeout)
        return r.returncode, (r.stdout or "") + (r.stderr or "")
    except subprocess.TimeoutExpired:
        return 124, "TIMEOUT"


def main():
    ap = argparse.ArgumentParser(description="智能车老司机 Skill 一键自检")
    ap.add_argument("--eprj3", help="可选：真实 .eprj3 工程路径，追加真实直读用例")
    a = ap.parse_args()

    checks = [
        ("power-buck", ["python", "scripts/power_circuit_generator.py", "--input", "7.4V转5V 2A", "--topology", "buck"]),
        ("power-ldo", ["python", "scripts/power_circuit_generator.py", "--input", "5V转3.3V 500mA LDO", "--topology", "ldo"]),
        ("signal", ["python", "scripts/signal_chain_generator.py", "--input", "电磁信号调理", "--gain", "100"]),
        ("bom_dfm", ["python", "scripts/bom_dfm_checker.py", "--project", "examples/board22.json", "--generate-power-on-checklist"]),
        ("pin_mapping", ["python", "scripts/pin_mapping_generator.py", "--project", "examples/board22.json", "--mcu", "STC32G", "--format", "markdown"]),
        ("debug", ["python", "scripts/debug_assistant.py", "--project", "examples/board22.json", "--symptom", "单片机一直复位"]),
        ("analyze-json", ["python", "scripts/analyze.py", "--project", "examples/board22.json", "--mcu", "STC32G", "--out", "_sc/aj"]),
        ("analyze-netlist", ["python", "scripts/analyze.py", "--netlist", "examples/demo_netlist.net", "--bom", "examples/demo_bom.csv", "--mcu", "STM32F103C8", "--out", "_sc/an"]),
        ("testgen-json", ["python", "scripts/test_program_generator.py", "--project", "examples/board22.json", "--mcu", "STC32G", "--out", "_sc/tg"]),
        ("pcb-verify", ["python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_pcb_verify.py"]),
        ("skill-docs", ["python", "-m", "unittest", "discover", "-s", "tests", "-p", "test_skill_docs.py"]),
        ("unittest", ["python", "-m", "unittest", "discover", "-s", "tests"]),
    ]
    if a.eprj3:
        checks += [
            ("analyze-eprj3", ["python", "scripts/analyze.py", "--project", a.eprj3, "--mcu", "STM32F103C8", "--out", "_sc/ep"]),
            ("testgen-eprj3", ["python", "scripts/test_program_generator.py", "--project", a.eprj3, "--mcu", "STC32G", "--out", "_sc/tge"]),
        ]
    else:
        print("[i] 未提供 --eprj3：跳过 .eprj3 直读用例（其余照测）")

    passed = failed = 0
    fails = []
    for name, argv in checks:
        rc, out = run(argv)
        ok = rc == 0
        print(("  [PASS] " if ok else "  [FAIL rc=%d] " % rc) + name)
        if ok:
            passed += 1
        else:
            failed += 1
            fails.append((name, out))
    print("\n结果: PASS=%d FAIL=%d" % (passed, failed))
    for name, out in fails:
        print("\n===== FAIL: %s =====" % name)
        print("\n".join(out.splitlines()[-12:]))
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())