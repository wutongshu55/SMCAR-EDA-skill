#!/usr/bin/env python3
"""加载 skill 内置知识库（位于 ../knowledge）。"""
import os
import csv
import json

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KDIR = os.path.join(BASE_DIR, "knowledge")


def _csv(name):
    p = os.path.join(KDIR, name)
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_basic_parts():
    """返回 {LCSC: row}。"""
    return {r.get("LCSC", "").strip(): r for r in _csv("jlc_basic_parts.csv") if r.get("LCSC")}


def load_replace_map():
    return _csv("basic_replace_map.csv")


def load_mcu():
    p = os.path.join(KDIR, "mcu_pins.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def load_rules():
    p = os.path.join(KDIR, "electrical_rules.json")
    with open(p, encoding="utf-8") as f:
        return json.load(f)