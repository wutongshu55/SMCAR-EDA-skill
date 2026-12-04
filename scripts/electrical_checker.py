#!/usr/bin/env python3
"""电气特性排雷：电容耐压、大电流线宽、LDO 压差过热、天线净空、DCDC 反馈布局。"""
import re


def _net_voltage(net, rules):
    if net.get("voltage") is not None:
        return net["voltage"]
    for h in rules["netVoltageHints"]:
        if re.search(h["pattern"], net["name"], re.I):
            return h["voltage"]
    return None


def _cap_voltage(comment, volt_field):
    if volt_field:
        try:
            return float(re.sub(r"[^0-9.]", "", str(volt_field)))
        except ValueError:
            pass
    m = re.search(r"(\d+(?:\.\d+)?)\s*V", comment or "", re.I)
    return float(m.group(1)) if m else None


def check_electrical(parsed, bom_rows, rules):
    issues = []
    ref_nets = {}
    for n in parsed.get("nets", []):
        for node in n["nodes"]:
            ref_nets.setdefault(node["ref"], []).append(n)

    # 1) 电容耐压
    derate = rules["capVoltageDerate"]
    for row in bom_rows:
        des = (row.get("Designator") or "").strip()
        comment = row.get("Comment") or ""
        cat = (row.get("Category") or "").lower()
        if not ("cap" in cat or re.search(r"(uF|nF|pF)", comment, re.I)):
            continue
        capv = _cap_voltage(comment, row.get("Voltage"))
        if capv is None:
            continue
        for net in ref_nets.get(des, []):
            v = _net_voltage(net, rules)
            if v and capv < v * derate:
                issues.append({
                    "level": "error", "designator": des, "net": net["name"],
                    "message": "%s 电容耐压 %gV 用于 %s（约 %gV），裕量不足(%gV < %gV×%g)；有击穿风险，建议换 50V/更大封装(如1206)或提高耐压"
                               % (des, capv, net["name"], v, capv, v, derate)})

    # 2) 大电流网络线宽
    hc = rules["highCurrentNetPattern"]
    for n in parsed.get("nets", []):
        if re.search(hc, n["name"], re.I):
            w = n.get("wireWidth")
            if w is None:
                issues.append({"level": "warn", "net": n["name"],
                               "message": "大电流网络 %s 未标注线宽；建议 PCB 线宽≥%gmm" % (n["name"], rules["minTraceWidth_mm"])})
            elif w < rules["minTraceWidth_mm"]:
                issues.append({"level": "error", "net": n["name"],
                               "message": "大电流网络 %s 线宽 %gmm < 要求 %gmm，请加粗" % (n["name"], w, rules["minTraceWidth_mm"])})

    # 3) LDO 压差过热
    for row in bom_rows:
        val = (row.get("Comment") or "").upper()
        if any(x in val for x in ["AMS1117", "LM1117", "RT9013", "LDO"]):
            des = (row.get("Designator") or "").strip()
            vs = [x for x in (_net_voltage(n, rules) for n in ref_nets.get(des, [])) if x]
            if len(vs) >= 2:
                vin, vout = max(vs), min(vs)
                drop = vin - vout
                if drop > rules["ldoDropoutWarn_V"]:
                    i = rules["ldoDefaultCurrent_A"]
                    issues.append({"level": "warn", "designator": des,
                                   "message": "%s LDO 压差 %.1fV (Vin%g→Vout%g)，按 %gA 估算功耗 %.2fW，可能过热；建议改 DCDC 或降流/加散热"
                                              % (des, drop, vin, vout, i, drop * i)})

    # 4) 天线净空
    for n in parsed.get("nets", []):
        if any(re.search(k, n["name"], re.I) for k in rules["antennaNetKeywords"]):
            issues.append({"level": "warn", "net": n["name"],
                           "message": "无线天线网络 %s：请保证天线下方/周围地平面净空，禁铺铜和走线" % n["name"]})

    # 5) DCDC 反馈布局
    for n in parsed.get("nets", []):
        if re.search(rules["dcdcFeedbackNetPattern"], n["name"], re.I):
            issues.append({"level": "warn", "net": n["name"],
                           "message": "DCDC 反馈网络 %s：走线远离电感/开关节点，取样点接输出电容处，避免耦合噪声" % n["name"]})

    return {"issues": issues}