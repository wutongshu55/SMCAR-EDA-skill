#!/usr/bin/env python3
"""EDA 数据源桥：把嘉立创 .eprj3 工程 / 解析后 JSON 转成审查输入(netlist + bom)。

- 离线路径（推荐、可复现）：直接解析工程文件，无需打开编辑器。
- 工程来自嘉立创EDA专业版，导出/保存即为 .eprj3 文件夹工程。
"""
import os
import json

try:
    from eprj3_parser import Eprj3Parser
except Exception:  # pragma: no cover
    Eprj3Parser = None


def load_project(path):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    low = path.lower()
    if low.endswith(".json"):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    if Eprj3Parser is None:
        raise RuntimeError("缺少 eprj3_parser.py，无法解析 .eprj3；请提供解析后的 JSON")
    return Eprj3Parser(path).parse()


def _guess_category(value, name):
    v = (value + " " + name).lower()
    if any(k in v for k in ["uf", "nf", "pf", "电容"]):
        return "Cap"
    tail = value.strip().lower()
    if value.replace(".", "", 1).isdigit() or tail.endswith("k") or tail.endswith("r") or "电阻" in v:
        return "Res"
    return ""


def project_to_inputs(parsed):
    comps = parsed.get("components", [])
    net_nodes = {}
    comp_out, bom_out = [], []
    for c in comps:
        ref = c.get("designator") or c.get("id") or ""
        value = c.get("value") or c.get("name") or ""
        fp = c.get("footprint") or ""
        props = c.get("properties") or {}
        lcsc = (props.get("LCSC") or props.get("Supplier Part")
                or props.get("supplierPart") or "")
        volt = props.get("Voltage") or props.get("voltage") or ""
        cat = props.get("Category") or props.get("category") or _guess_category(value, c.get("name", ""))
        comp_out.append({"ref": ref, "value": value, "footprint": fp})
        bom_out.append({"Designator": ref, "Comment": value, "Footprint": fp,
                        "LCSC": lcsc, "Voltage": volt, "Category": cat})
        for pin in c.get("pins", []) or []:
            net = pin.get("net") or ""
            name = pin.get("name") or pin.get("number") or ""
            if net:
                net_nodes.setdefault(net, []).append({"ref": ref, "pin": name})
    # 合并 nets[].pins（若工程显式给出连接关系）
    for n in parsed.get("nets", []) or []:
        nm = n.get("name") or ""
        for p in n.get("pins", []) or []:
            ref = p.get("ref") or p.get("designator") or ""
            pin = p.get("pin") or p.get("name") or ""
            if nm and ref:
                lst = net_nodes.setdefault(nm, [])
                if not any(x["ref"] == ref and x["pin"] == pin for x in lst):
                    lst.append({"ref": ref, "pin": pin})
    nets = [{"name": nm, "nodes": nodes, "wireWidth": None, "voltage": None}
            for nm, nodes in net_nodes.items()]
    return {"components": comp_out, "nets": nets}, bom_out