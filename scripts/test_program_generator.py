#!/usr/bin/env python3
"""根据原理图/网表生成「板级分模块测试程序」(C 自检骨架)。

输入：.eprj3 工程 / 解析后 JSON / 网表；按网表识别各功能模块，生成对应测试函数骨架，
引脚宏来自真实工程（pin_def.h）。输出 board_selftest.c / board_selftest.h / pin_def.h / README.txt。

用法：
  python scripts/test_program_generator.py --project "<工程.eprj3>" --mcu STC32G --out tests_gen
  python scripts/test_program_generator.py --netlist examples/demo_netlist.net --mcu STM32F103C8 --out tests_gen
"""
import argparse
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

from netlist_parser import parse_netlist
from knowledge_loader import load_mcu, load_rules
from pin_checker import check_pins
from pin_def_generator import gen_pin_def
from eda_source import is_eprj3, export_netlist_via_cli, load_project, project_to_inputs


def get_parsed(args):
    if args.project:
        if is_eprj3(args.project):
            return parse_netlist(export_netlist_via_cli(args.project))
        return project_to_inputs(load_project(args.project))[0]
    return parse_netlist(args.netlist)


def _match(names, pattern):
    return [n for n in names if re.search(pattern, n, re.I)]


def detect_modules(parsed):
    names = [n.get("name", "") for n in parsed.get("nets", [])]
    return {
        "power": _match(names, r"3V3|3\.3V|(?<![\d.])5V|VBAT|VBUS|VCC|PWR"),
        "i2c": _match(names, r"SCL|SDA"),
        "uart": _match(names, r"TX|RX|UART"),
        "pwm": _match(names, r"PWM|MOTOR|IN1|IN2"),
        "adc": _match(names, r"ADC|SENS|SENSOR|CUR"),
        "led": _match(names, r"LED"),
        "spi": _match(names, r"MISO|MOSI|SCK|SPI"),
    }


PROTO = {
    "power": "int test_power_rails(void);",
    "i2c": "int test_i2c_oled(void);",
    "uart": "int test_uart(void);",
    "pwm": "int test_motor_pwm(void);",
    "adc": "int test_adc_sensor(void);",
    "led": "int test_led(void);",
    "spi": "int test_spi(void);",
}


def build_header(mcu, mods):
    L = ["#ifndef BOARD_SELFTEST_H", "#define BOARD_SELFTEST_H",
         "", "#include \"pin_def.h\"", "", "/* MCU: %s 自动生成的板级自检接口 */" % mcu, ""]
    for k in ("power", "i2c", "uart", "pwm", "adc", "led", "spi"):
        if mods.get(k):
            L.append(PROTO[k])
    L += ["", "int board_selftest_run(void);", "", "#endif // BOARD_SELFTEST_H", ""]
    return "\n".join(L)


def _fmt(nets):
    return ", ".join(nets) if nets else "(无)"


def build_c(mcu, mods, pinmap):
    pins = {}
    for e in pinmap:
        pins.setdefault(e["net"], e["pin"])
    L = ["// 自动生成的板级自检程序（骨架）", "// 由 智能车「老司机」Skill 根据原理图生成。",
         "// 外设库(ADC/UART/I2C/PWM)请按所用 MCU/IDE 适配；此处给出流程与引脚。",
         "#include \"board_selftest.h\"", "#include <stdio.h>", "", "static int g_fail = 0;", ""]

    if mods.get("power"):
        L += ["// 电源轨静态检查：上电前用万用表测对地电阻，上电后测电压",
              "int test_power_rails(void) {",
              "    // 待测电源网: %s" % _fmt(mods["power"]),
              "    printf(\"[POWER] 请测电压: %s\\n\", \"%s\");" % (_fmt(mods["power"]), _fmt(mods["power"])),
              "    // 例: adc_read(CH_VCC33) 与期望值比较", "    return 0;", "}", ""]
    if mods.get("i2c"):
        L += ["int test_i2c_oled(void) {",
              "    // I2C 网: %s" % _fmt(mods["i2c"]),
              "    // i2c_scan(); 期望发现 OLED(0x3C/0x3D) 等设备", "    return 0;", "}", ""]
    if mods.get("uart"):
        L += ["int test_uart(void) {",
              "    // 串口网: %s" % _fmt(mods["uart"]),
              "    // uart_init(); 回环/打印测试字符串", "    return 0;", "}", ""]
    if mods.get("pwm"):
        L += ["int test_motor_pwm(void) {",
              "    // 电机 PWM 网: %s" % _fmt(mods["pwm"]),
              "    // 逐步增加占空比，观察电机转动/驱动电流（限流!）", "    return 0;", "}", ""]
    if mods.get("adc"):
        L += ["int test_adc_sensor(void) {",
              "    // 模拟/传感器网: %s" % _fmt(mods["adc"]),
              "    // ADC 采样，判断是否在合理范围", "    return 0;", "}", ""]
    if mods.get("led"):
        L += ["int test_led(void) {",
              "    // LED 网: %s" % _fmt(mods["led"]),
              "    // 闪烁 LED 确认连线与极性", "    return 0;", "}", ""]
    if mods.get("spi"):
        L += ["int test_spi(void) {",
              "    // SPI 网: %s" % _fmt(mods["spi"]),
              "    // spi_init(); 读设备 ID 校验", "    return 0;", "}", ""]

    L += ["int board_selftest_run(void) {", "    g_fail = 0;", "    printf(\"=== Board Self Test (%s) ===\\n\");" % mcu]
    for k in ("power", "i2c", "uart", "pwm", "adc", "led", "spi"):
        if mods.get(k):
            L.append("    g_fail += %s();" % PROTO[k].split("(")[0].replace("int ", ""))
    L += ["    printf(\"=== %s ===\\n\", g_fail ? \"FAIL\" : \"PASS\");",
          "    return g_fail;", "}", ""]
    # 引脚对照注释
    L.append("/* 引脚对照（网络 -> MCU引脚）:")
    for e in pinmap:
        L.append("   %-12s -> %s" % (e["net"], e["pin"]))
    L.append("*/")
    L.append("")
    return "\n".join(L)


def main():
    ap = argparse.ArgumentParser(description="根据原理图/网表生成板级分模块测试程序")
    ap.add_argument("--project", help=".eprj3 工程/目录（推荐）或解析后 JSON")
    ap.add_argument("--netlist", help="网表 .net（可选，替代 --project）")
    ap.add_argument("--mcu", default="STC32G", help="MCU 型号")
    ap.add_argument("--out", default="tests_gen", help="输出目录")
    a = ap.parse_args()
    if not a.project and not a.netlist:
        ap.error("请提供 --project 或 --netlist")

    parsed = get_parsed(a)
    pinres = check_pins(parsed, a.mcu, load_rules(), load_mcu())
    pinmap = pinres.get("pinmap", [])
    mods = detect_modules(parsed)
    detected = [k for k in ("power", "i2c", "uart", "pwm", "adc", "led", "spi") if mods.get(k)]

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "pin_def.h"), "w", encoding="utf-8") as f:
        f.write(gen_pin_def(pinmap, a.mcu))
    with open(os.path.join(a.out, "board_selftest.h"), "w", encoding="utf-8") as f:
        f.write(build_header(a.mcu, mods))
    with open(os.path.join(a.out, "board_selftest.c"), "w", encoding="utf-8") as f:
        f.write(build_c(a.mcu, mods, pinmap))
    with open(os.path.join(a.out, "README.txt"), "w", encoding="utf-8") as f:
        f.write("板级自检程序（自动生成）\nMCU: %s\n检测到模块: %s\n"
                "把 pin_def.h / board_selftest.h / board_selftest.c 加入 MCU 工程，\n"
                "在 main 里调用 board_selftest_run()，按 printf 提示逐项测试；\n"
                "外设读写需按所用库补全。\n" % (a.mcu, ", ".join(detected) or "(无)"))

    print("已生成板级测试程序 -> %s" % a.out)
    print("  MCU: %s" % a.mcu)
    print("  检测到模块: %s" % (", ".join(detected) or "(无)"))
    print("  文件: pin_def.h / board_selftest.h / board_selftest.c / README.txt")
    print("  引脚映射条数: %d" % len(pinmap))
    return 0


if __name__ == "__main__":
    sys.exit(main())