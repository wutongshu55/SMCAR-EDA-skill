#!/usr/bin/env python3
"""解析网表：
- 嘉立创专业版 JSON 网表（v2.0.0，含 components.props / pinInfoMap.net）——真实接入主格式
- Protel 风格 .net（(Net ...(Node (Ref)(Pin))) ）——兼容旧格式

统一返回 {components, nets, bom(可选)}。
"""
import json
import re
import sys

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")


# ---------- Protel 风格 ----------
def _blocks(text, keyword):
    out = []
    i, n = 0, len(text)
    pat = re.compile(r"\(" + re.escape(keyword) + r"\b")
    while i < n:
        m = pat.search(text, i)
        if not m:
            break
        start = m.start()
        depth, j = 0, start
        while j < n:
            if text[j] == "(":
                depth += 1
            elif text[j] == ")":
                depth -= 1
                if depth == 0:
                    break
            j += 1
        out.append(text[start:j + 1])
        i = j + 1
    return out


def _field(blk, key):
    m = re.search(r"\(" + re.escape(key) + r"\s+\"?([^()\s\"]+)\"?\s*\)", blk)
    return m.group(1) if m else None


def _num(s):
    try:
        return float(s)
    except (TypeError, ValueError):
        return None


def _parse_protel(text):
    comps = {}
    for blk in _blocks(text, "Comp"):
        ref = _field(blk, "Ref")
        if ref:
            comps[ref] = {"ref": ref, "value": _field(blk, "Value") or "",
                          "footprint": _field(blk, "Footprint") or ""}
    nets = []
    for blk in _blocks(text, "Net"):
        head = re.match(r"\(\s*Net\s+(\S+)", blk)
        name = head.group(1) if head else ""
        nodes = []
        for nb in _blocks(blk, "Node"):
            r, p = _field(nb, "Ref"), _field(nb, "Pin")
            if r is not None and p is not None:
                nodes.append({"ref": r, "pin": p})
        nets.append({"name": name, "nodes": nodes,
                     "wireWidth": _num(_field(blk, "WireWidth")),
                     "voltage": _num(_field(blk, "Voltage"))})
    return {"components": list(comps.values()), "nets": nets}


# ---------- 嘉立创专业版 JSON 网表 ----------
def _guess_cat(name, props):
    v = (str(name) + " " + str(props.get("Description", ""))).lower()
    if any(k in v for k in ["uf", "nf", "pf", "电容"]):
        return "Cap"
    tail = str(name).strip().lower()
    if str(name).replace(".", "", 1).isdigit() or tail.endswith("k") or tail.endswith("r") or "电阻" in v:
        return "Res"
    return ""


def _parse_jlc_json(data):
    comps = data.get("components", {})
    out, bom = [], []
    net_nodes = {}
    for cid, c in comps.items():
        p = c.get("props", {}) or {}
        ref = p.get("Designator") or p.get("Unique ID") or cid
        name = p.get("Manufacturer Part") or p.get("Value") or p.get("DeviceName") or ""
        if isinstance(name, str) and name.startswith("={"):
            name = p.get("DeviceName") or name
        fp = p.get("FootprintName") or p.get("Footprint") or ""
        lcsc = p.get("Supplier Part") or ""
        part_class = p.get("JLCPCB Part Class") or ""
        volt = p.get("Voltage Rating") or ""
        cat = p.get("Category") or _guess_cat(name, p)
        out.append({"ref": ref, "value": name, "footprint": fp,
                    "lcsc": lcsc, "partClass": part_class})
        bom.append({"Designator": ref, "Comment": name, "Footprint": fp, "LCSC": lcsc,
                    "Voltage": volt, "Category": cat, "PartClass": part_class})
        for k, pin in (c.get("pinInfoMap") or {}).items():
            net = (pin.get("net") or "").strip()
            if net:
                pin_name = pin.get("name") or pin.get("number") or k
                net_nodes.setdefault(net, []).append({"ref": ref, "pin": pin_name})
    nets = [{"name": nm, "nodes": nd, "wireWidth": None, "voltage": None}
            for nm, nd in net_nodes.items()]
    return {"components": out, "nets": nets, "bom": bom}


def parse_netlist(path):
    with open(path, encoding="utf-8", errors="ignore") as f:
        text = f.read()
    stripped = text.lstrip("\ufeff \t\r\n")
    if stripped.startswith("{"):
        try:
            data = json.loads(text)
        except json.JSONDecodeError:
            data = None
        if isinstance(data, dict) and isinstance(data.get("components"), dict):
            return _parse_jlc_json(data)
    return _parse_protel(text)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("用法: python netlist_parser.py <file.net>")
        sys.exit(1)
    print(json.dumps(parse_netlist(sys.argv[1]), ensure_ascii=False, indent=2))