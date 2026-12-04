#!/usr/bin/env python3
"""EDA 数据源桥：把嘉立创 .eprj3 工程 / 解析后 JSON 转成审查输入(netlist + bom)。

- `.eprj3`（文件或工程目录）：用 easyeda-cli 真实打开工程并导出真实网表（JSON），再解析。**推荐，直接读工程文件。**
- 解析后 JSON：直接读取（兼容旧用法）。
"""
import base64
import json
import os
import shutil
import tempfile


def is_eprj3(path):
    if not path:
        return False
    if os.path.isdir(path):
        return any(f.lower().endswith(".eprj3") for f in os.listdir(path))
    return str(path).lower().endswith(".eprj3")


def resolve_eprj3_file(path):
    """工程目录 → 其中的 .eprj3 文件；文件则原样返回。"""
    if os.path.isdir(path):
        for f in os.listdir(path):
            if f.lower().endswith(".eprj3"):
                return os.path.join(path, f)
        raise FileNotFoundError("目录下未找到 .eprj3：%s" % path)
    return path


def _cli_name(cli):
    if cli:
        return cli
    for c in ("lceda-pro", "easyeda-pro"):
        if shutil.which(c):
            return c
    return "lceda-pro"


def export_netlist_via_cli(project_path, cli=None, out_dir=None):
    """用 easyeda-cli 打开 .eprj3 工程并导出真实网表文件，返回网表文件路径。"""
    import export_from_eda as ex  # 复用其 invoke/净表 JS

    c = _cli_name(cli)
    proj = resolve_eprj3_file(project_path)
    proj_abs = os.path.abspath(proj)
    target = os.path.basename(proj_abs).replace(".eprj3", "").replace(".eprj3", "")

    # 1) 复用已打开该工程的会话，否则 open 打开（会启动客户端）
    sid = None
    try:
        env = ex._parse_envelope(ex._run([c, "session", "list"]).stdout)
        for s in (env.get("value") or []):
            if target and target in (s.get("title") or ""):
                sid = s.get("sessionId")
                break
    except Exception:
        pass
    if not sid:
        r = ex._run([c, "open", "--path", proj_abs])
        env = ex._parse_envelope(r.stdout)
        if not env.get("ok"):
            raise RuntimeError("打开 .eprj3 失败: " + (r.stdout or r.stderr)[:300])
        sid = env["value"]["sessionId"]

    # 2) 导出真实网表（JSON）
    v = ex._invoke(c, sid, ex.NETLIST_JS)
    od = out_dir or tempfile.mkdtemp(prefix="eprj3_net_")
    os.makedirs(od, exist_ok=True)
    p = os.path.join(od, "netlist.net")
    if v.get("text"):
        with open(p, "w", encoding="utf-8") as f:
            f.write(v["text"])
    elif v.get("b64"):
        with open(p, "wb") as f:
            f.write(base64.b64decode(v["b64"]))
    else:
        raise RuntimeError("导出网表为空: " + str(v)[:200])
    return p


def load_project(path):
    if not os.path.exists(path):
        raise FileNotFoundError(path)
    if str(path).lower().endswith(".json"):
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    raise RuntimeError("load_project 仅用于 JSON；.eprj3 请用 export_netlist_via_cli")


def _guess_category(value, name):
    v = (str(value) + " " + str(name)).lower()
    if any(k in v for k in ["uf", "nf", "pf", "电容"]):
        return "Cap"
    tail = str(value).strip().lower()
    if str(value).replace(".", "", 1).isdigit() or tail.endswith("k") or tail.endswith("r") or "电阻" in v:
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
        lcsc = (props.get("LCSC") or props.get("Supplier Part") or props.get("supplierPart") or "")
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

def materialize_project_json(project_path, cli=None):
    """把 .eprj3 工程转换为其它子脚本可用的「解析后工程 JSON」临时文件，返回其路径。
    非 .eprj3（已是 JSON）则原样返回。"""
    if not is_eprj3(project_path):
        return project_path
    from netlist_parser import parse_netlist
    net = export_netlist_via_cli(project_path, cli=cli)
    parsed = parse_netlist(net)
    pins_by_ref = {}
    for n in parsed.get("nets", []):
        for nd in n["nodes"]:
            pins_by_ref.setdefault(nd["ref"], []).append({"name": nd["pin"], "net": n["name"]})
    comps = []
    for c in parsed.get("components", []):
        ref = c.get("ref") or c.get("designator") or ""
        comps.append({"id": ref, "designator": ref, "name": c.get("value") or "",
                      "value": c.get("value") or "", "footprint": c.get("footprint") or "",
                      "pins": pins_by_ref.get(ref, [])})
    proj = {"name": "project", "components": comps,
            "nets": [{"name": n["name"]} for n in parsed.get("nets", [])]}
    out_dir = tempfile.mkdtemp(prefix="eprj3_json_")
    p = os.path.join(out_dir, "project.json")
    with open(p, "w", encoding="utf-8") as f:
        json.dump(proj, f, ensure_ascii=False)
    return p