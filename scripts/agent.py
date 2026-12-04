#!/usr/bin/env python3
"""智能车「老司机」——统一自然语言入口。

四大能力串起来，输入可直接给 `.eprj3` 工程（内部自动转真实网表），无需手写 JSON：
  - 引脚冲突自检/智能规划   (analyze.py / pin_checker)
  - 经典外围电路一键生成     (power_circuit_generator / signal_chain_generator)
  - DFM+基础库+上电清单      (bom_dfm_checker)
  - 软硬件联调 Debug         (debug_assistant / pin_mapping_generator)

用法示例：
  python scripts/agent.py --project "<工程.eprj3 或 工程目录>" --mcu STC32G \
      --power "5V转3.3V 500mA LDO" --signal "电磁信号调理" \
      --symptom "单片机一直复位" --ask "全面检查这块智能车主板" --out reports
"""
import argparse
import html
import os
import re
import subprocess
import sys
import time

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
from eda_source import is_eprj3, materialize_project_json  # noqa: E402


def _run(script, args):
    cmd = [sys.executable, os.path.join(BASE, script)] + args
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")
    dt = round(time.time() - t0, 2)
    out = (r.stdout or "") + (("\n[stderr] " + r.stderr) if (r.stderr or "").strip() else "")
    return r.returncode, out.strip(), dt


class Runner:
    def __init__(self, out_dir):
        self.out = out_dir
        self.steps = []
        os.makedirs(out_dir, exist_ok=True)

    def _save(self, name, text):
        p = os.path.join(self.out, name)
        with open(p, "w", encoding="utf-8") as f:
            f.write(text)
        return p

    def step(self, name, script, args, save_as=None):
        print("[*] " + name + " ...")
        rc, out, dt = _run(script, args)
        status = "OK" if rc == 0 else "FAIL"
        saved = self._save(save_as, out) if save_as else None
        self.steps.append({"name": name, "status": status, "sec": dt, "out": out, "saved": saved})
        self.write_status()
        print("    -> %s (%.2fs)" % (status, dt))
        return rc, out

    def write_status(self):
        done = sum(1 for s in self.steps if s["status"] == "OK")
        rows = "".join(
            "<tr class='%s'><td>%s</td><td>%s</td><td>%ss</td><td><pre>%s</pre></td></tr>" % (
                "ok" if s["status"] == "OK" else "fail",
                html.escape(s["name"]), s["status"], s["sec"],
                html.escape("\n".join(s["out"].splitlines()[:6]))) for s in self.steps)
        page = """<!doctype html><meta charset="utf-8"><title>老司机·进度监控</title>
<style>body{font-family:system-ui,'Microsoft YaHei';margin:24px;background:#0f172a;color:#e2e8f0}
h1{font-size:18px}.bar{color:#94a3b8;margin-bottom:12px}table{border-collapse:collapse;width:100%%}
td,th{border:1px solid #334155;padding:8px;vertical-align:top;font-size:13px}
th{background:#1e293b}tr.ok td:first-child{border-left:4px solid #22c55e}
tr.fail td:first-child{border-left:4px solid #ef4444}pre{white-space:pre-wrap;margin:0;color:#cbd5e1;font-size:12px}</style>
<h1>🚗 智能车老司机 · 任务进度监控</h1>
<div class="bar">更新时间 %s ｜ 已完成 %d/%d 步</div>
<table><tr><th>步骤</th><th>状态</th><th>耗时</th><th>输出摘要</th></tr>%s</table>
<meta http-equiv="refresh" content="3">""" % (time.strftime("%Y-%m-%d %H:%M:%S"), done, len(self.steps), rows)
        with open(os.path.join(self.out, "status.html"), "w", encoding="utf-8") as f:
            f.write(page)

    def build_report(self, title):
        L = ["# 硬件排查测试报告 · " + title, "",
             "> 由 智能车「老司机」 Skill 自动生成 ｜ " + time.strftime("%Y-%m-%d %H:%M:%S"), "",
             "## 执行概览", "", "| 步骤 | 状态 | 耗时(s) |", "|------|------|------|"]
        for s in self.steps:
            L.append("| %s | %s | %s |" % (s["name"], "✅" if s["status"] == "OK" else "❌", s["sec"]))
        L.append("")
        for s in self.steps:
            L.append("## " + s["name"])
            L.append("")
            L.append("```")
            L.append(s["out"].rstrip()[:4000])
            L.append("```")
            L.append("")
        p = os.path.join(self.out, "硬件排查测试报告.md")
        with open(p, "w", encoding="utf-8") as f:
            f.write("\n".join(L) + "\n")
        return p


def main():
    ap = argparse.ArgumentParser(description="智能车老司机 · 统一自然语言入口（支持 .eprj3 工程）")
    ap.add_argument("--ask", default="", help="自然语言需求（关键词路由）")
    ap.add_argument("--project", help="嘉立创 .eprj3 工程文件/工程目录（推荐）或解析后 JSON")
    ap.add_argument("--mcu", default="STC32G", help="MCU 型号")
    ap.add_argument("--power", help='电源需求，如 "5V转3.3V 500mA LDO"')
    ap.add_argument("--signal", help="信号调理需求，如 电磁信号调理")
    ap.add_argument("--symptom", help="故障现象，如 单片机一直复位")
    ap.add_argument("--out", default="reports", help="输出目录")
    a = ap.parse_args()

    ask = a.ask or ""
    out = a.out
    r = Runner(out)
    ran = 0

    # 1) 电源
    power = a.power
    if not power:
        m = re.search(r"(\d+(?:\.\d+)?V\s*转\s*\d+(?:\.\d+)?V[^,，。;；]*)", ask)
        if m:
            power = m.group(1)
    if power:
        topo = ["--topology", "ldo"] if ("LDO" in power.upper()) else []
        r.step("经典外围电路·电源方案(" + power + ")", "power_circuit_generator.py",
               ["--input", power] + topo, "power.txt")
        ran += 1

    # 2) 信号调理
    signal = a.signal
    if not signal and any(k in ask for k in ["信号调理", "运放", "PGA", "增益", "电磁"]):
        signal = "电磁信号调理"
    if signal:
        r.step("经典外围电路·信号调理(" + signal + ")", "signal_chain_generator.py",
               ["--input", signal], "signal.txt")
        ran += 1

    # 3) 工程相关
    if a.project:
        # 给 .eprj3 时，其它子脚本需要「解析后工程 JSON」，这里自动物化一份
        proj_json = a.project
        if is_eprj3(a.project):
            try:
                proj_json = materialize_project_json(a.project)
            except Exception as e:
                print("[!] .eprj3 转换失败，其余工程步骤将跳过: " + str(e))
                proj_json = None
        r.step("引脚冲突自检 + 电气/BOM 审查", "analyze.py",
               ["--project", a.project, "--mcu", a.mcu, "--out", os.path.join(out, "analyze_report")], None)
        ran += 1
        if proj_json:
            r.step("软硬件协同·引脚映射表", "pin_mapping_generator.py",
                   ["--project", proj_json, "--mcu", a.mcu, "--format", "markdown",
                    "--output", os.path.join(out, "pin_mapping.md")], "pin_mapping.txt")
            ran += 1
            r.step("生成板级分模块测试程序", "test_program_generator.py",
                   ["--project", a.project, "--mcu", a.mcu,
                    "--out", os.path.join(out, "tests_gen")], "selftest_gen.txt")
            ran += 1
            r.step("打样前 DFM + 上电前静态测试清单", "bom_dfm_checker.py",
                   ["--project", proj_json, "--generate-power-on-checklist",
                    "--output", os.path.join(out, "power_on_checklist.md")], "dfm.txt")
            ran += 1
            sym = a.symptom
            if not sym and any(k in ask for k in ["复位", "发热", "不转", "通信", "异常", "故障", "不通"]):
                sym = ask
            if sym:
                r.step("软硬件联调 Debug(" + sym + ")", "debug_assistant.py",
                       ["--project", proj_json, "--symptom", sym,
                        "--output", os.path.join(out, "debug_tree.md")], "debug.txt")
                ran += 1

    if ran == 0:
        print("未识别到任务。示例：")
        print('  python scripts/agent.py --project "<工程.eprj3>" --mcu STC32G '
              '--power "5V转3.3V 500mA LDO" --signal "电磁信号调理" --symptom "单片机一直复位" --out reports')
        return 2

    rep = r.build_report("智能车主板")
    r.write_status()
    print("\n[✓] 完成，共 %d 步。" % ran)
    print("    报告: " + rep)
    print("    进度页: " + os.path.join(out, "status.html"))
    return 0


if __name__ == "__main__":
    sys.exit(main())