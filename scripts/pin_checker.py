#!/usr/bin/env python3
"""MCU 引脚复用冲突检查：网表连接 × MCU 引脚功能表 交叉比对。"""
import re

POWER_PIN = re.compile(
    r"^(VDD|VSS|VDDA|VSSA|VBAT|VCC|GND|GNDA|AVDD|AGND|VREF|VDDIO|VSSIO|VDD33|VSS33)\b", re.I)


def _net_func(name, func_hints):
    for h in func_hints:
        if re.search(h["pattern"], name, re.I):
            return h["func"]
    return None


def _find_alt(pins, func, func_kw):
    kw = func_kw.get(func, "")
    if not kw:
        return None
    for p, fs in pins.items():
        if any(re.search(kw, fn, re.I) for fn in fs):
            return p
    return None


def check_pins(parsed, mcu_name, rules, mcu_db):
    issues, pinmap = [], []
    mcu = mcu_db.get(mcu_name)
    if not mcu:
        return {"issues": [{"level": "warn",
                            "message": "未内置型号 %s 的引脚表，跳过引脚冲突检查（可在 knowledge/mcu_pins.json 增补）" % mcu_name}],
                "pinmap": []}
    pins = mcu.get("pins", {})
    func_hints = rules["netFunctionHints"]
    func_kw = rules["funcToKeyword"]

    mcu_refs = set()
    for c in parsed.get("components", []):
        v = (c.get("value") or "").upper()
        f = (c.get("footprint") or "").upper()
        if mcu_name.upper() in v or mcu_name.upper() in f:
            mcu_refs.add(c["ref"])
    if not mcu_refs:
        return {"issues": [{"level": "warn",
                            "message": "工程中未找到与型号 %s 匹配的 MCU 元件，跳过引脚冲突检查（可用 --mcu 指定正确型号）" % mcu_name}],
                "pinmap": []}

    for net in parsed.get("nets", []):
        func = _net_func(net["name"], func_hints)
        for node in net["nodes"]:
            if node["ref"] not in mcu_refs:
                continue
            pin = node["pin"]
            if POWER_PIN.match(pin):
                continue
            info = pins.get(pin)
            if info is None:
                issues.append({"level": "warn", "net": net["name"], "pin": pin,
                               "message": "%s 未定义引脚 %s（网表 pin=%s），请核对封装/网表" % (mcu_name, pin, pin)})
                continue
            pinmap.append({"net": net["name"], "pin": pin, "func": func})
            if func and func in func_kw:
                kw = func_kw[func]
                if not any(re.search(kw, fn, re.I) for fn in info):
                    alt = _find_alt(pins, func, func_kw)
                    tail = ("；建议改用 %s" % alt) if alt else "；请更换引脚"
                    issues.append({
                        "level": "error", "net": net["name"], "pin": pin,
                        "message": "引脚 %s 被用于 [%s]（网络 %s），但其复用功能为 %s，不含所需功能%s"
                                   % (pin, func, net["name"], info, tail)})
    return {"issues": issues, "pinmap": pinmap}