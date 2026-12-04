#!/usr/bin/env python3
"""通过 easyeda-cli 从运行中的编辑器导出网表/PNG（可选桥接）。

前提：
- 已安装嘉立创EDA专业版 v4.1.70+，并已打开目标工程（有可见窗口）。
- 会话ID：运行 `lceda-pro session list` 获取。

若导出失败（编辑器未开/权限/版本/接口 beta 不稳定），请改为在 EDA 菜单手动导出，
或直接用离线 `analyze.py --project <工程.eprj3/JSON>`。
"""
import argparse
import base64
import json
import os
import subprocess
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


def _run(cmd):
    return subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="ignore")


def _parse_envelope(out):
    try:
        return json.loads(out)
    except Exception:
        start = out.find("{")
        return json.loads(out[start:]) if start >= 0 else {}


def _invoke(cli, session, code):
    r = _run([cli, "invoke", "--session", session, "--ext-uuid", "eda", "--code", code])
    env = _parse_envelope(r.stdout)
    if not env.get("ok"):
        raise RuntimeError("invoke 失败: " + (r.stdout or r.stderr)[:400])
    return env.get("value")


# 关键：page uuid 在 s[0].page[0].uuid；只调 getNetlistFile（不调会拖垮服务的 getNetlist）
_OPEN_PAGE = (
    "const s = await eda.dmt_Schematic.getAllSchematicsInfo();"
    "const pg = (s && s[0] && s[0].page && s[0].page[0]) ? s[0].page[0].uuid : null;"
    "if (pg) { await eda.dmt_EditorControl.openDocument(pg);"
    " await new Promise(r=>setTimeout(r,1800)); }"
)

NETLIST_JS = (
    _OPEN_PAGE +
    "const f = await eda.sch_ManufactureData.getNetlistFile();"
    "if (!f) return { error: 'getNetlistFile returned empty' };"
    "if (typeof f === 'string') return { text: f };"
    "const b64 = await new Promise(res=>{const rd=new FileReader();"
    "rd.onload=()=>res(String(rd.result).split(',')[1]||'');rd.readAsDataURL(f);});"
    "return { b64, kind: (f && f.constructor && f.constructor.name) || typeof f };"
)

PNG_JS = (
    _OPEN_PAGE +
    "const png = await eda.sch_ManufactureData.getPngFile('sch.png', {width:1600});"
    "const b64 = await new Promise(res=>{const rd=new FileReader();"
    "rd.onload=()=>res(String(rd.result).split(',')[1]||'');rd.readAsDataURL(png);});"
    "return { b64 };"
)


def _save(v, out_dir, name):
    if not v:
        return None
    if v.get("text"):
        p = os.path.join(out_dir, name)
        with open(p, "w", encoding="utf-8") as fp:
            fp.write(v["text"])
        return p
    if v.get("b64"):
        p = os.path.join(out_dir, name)
        with open(p, "wb") as fp:
            fp.write(base64.b64decode(v["b64"]))
        return p
    return None


def main():
    ap = argparse.ArgumentParser(description="用 easyeda-cli 从编辑器导出网表/PNG")
    ap.add_argument("--cli", default="lceda-pro", help="lceda-pro 或 easyeda-pro")
    ap.add_argument("--session", help="会话ID；缺省则列出会话后退出")
    ap.add_argument("--out", default="eda_export", help="输出目录")
    ap.add_argument("--what", default="netlist,png", help="netlist,png 子集")
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    if not a.session:
        r = _run([a.cli, "session", "list"])
        print("会话列表（请用 --session 指定）：\n" + (r.stdout or r.stderr))
        return 0

    wants = set(x.strip() for x in a.what.split(","))
    ok = 0
    if "netlist" in wants:
        try:
            v = _invoke(a.cli, a.session, NETLIST_JS)
            p = _save(v, a.out, "netlist.net")
            if p:
                print("网表已导出:", p)
                ok += 1
            else:
                print("网表导出为空:", v)
        except Exception as e:
            print("网表导出失败:", e)
    if "png" in wants:
        try:
            v = _invoke(a.cli, a.session, PNG_JS)
            p = _save(v, a.out, "sch.png")
            if p:
                print("PNG 已导出:", p)
                ok += 1
            else:
                print("PNG 导出失败:", v)
        except Exception as e:
            print("PNG 导出失败:", e)
    if ok == 0:
        print("未导出任何文件。请确认编辑器已打开工程；或改用离线 analyze.py --project <工程>")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())