---
name: smartcar-hw-assistant
description: >-
  智能车硬件「排雷」与协同专家。面向全国大学生智能车竞赛主板/驱动板的设计复盘、打样前审查与软硬件交接。
  不直接修改 EDA 画布——由用户从嘉立创EDA导出网表(.net)/BOM(.csv) 作为输入，本 skill 基于内置知识库完成：
  (1) BOM 基础库合规审查并给出同参数基础库平替；(2) 电气特性排雷（电容耐压/大电流线宽/LDO压差过热/天线净空/DCDC反馈）；
  (3) MCU 引脚复用冲突检测并生成 pin_def.h。纯脚本+知识库驱动，可运行于任意 AI 客户端（扣子/Dify/Claude/MCP 等）。
  Trigger on: "排雷","网表审查","BOM审查","基础库","平替","引脚冲突","pin_def","软硬件交接","打样前检查",
  "智能车","嘉立创","非基础库","耐压","线宽","DCDC","LDO","NRF24L01",".net","BOM","DRC".
---
# 智能车硬件「排雷」与协同专家 (SmartCar-HW-Assistant)

面向全国大学生智能车竞赛的**硬件设计复盘 / 打样前审查 / 软硬件交接**。把"导出网表+BOM → AI 审查 → 报告 + pin_def.h"
做成可复用、可复现的 Skill。**不要求 AI 直接改画布**，只对用户导出的设计文件做分析。

## 适用场景

- **引脚冲突/配置反人类**：ADC 通道误配给高频 PWM、串口占用外部晶振脚、天线未净空等。
- **选型不省钱**：用了大量"扩展库"元件，嘉立创 SMT 贴片附加费飙升。
- **软硬脱节**：画完板，软件同学只能对着 PDF 逐个找引脚，效率低且易错。

## 输入准备（用户侧，1 分钟）

1. 在嘉立创EDA专业版导出**网表**（Protel 风格 `.net`）与 **BOM**（`.csv`）。
2. 告诉 AI 主控 **MCU 型号**（内置 `STM32F103C8 / STC32G / TC264`，可在 `knowledge/mcu_pins.json` 增补）。

> 网表解析支持：`(Net <名> (Node (Ref <位号>)(Pin <引脚>)) ...)` 与 `(Comp (Ref)(Value)(Footprint))`，
> 可选 `(Voltage <V>)`、`(WireWidth <mm>)` 属性辅助电气检查。Pin 可为引脚名(PA8)或引脚号。

## 三项核心能力

| 能力 | 做什么 | 依赖 |
|------|--------|------|
| ① BOM 基础库合规 | 揪出非嘉立创基础库元件，给同参数基础库**平替**（省贴片费） | `knowledge/jlc_basic_parts.csv`、`basic_replace_map.csv` |
| ② 电气特性排雷 | 电容耐压裕量、大电流网络线宽(≥1.5mm)、LDO 压差过热、天线净空、DCDC 反馈布局 | `knowledge/electrical_rules.json` |
| ③ 软硬件协同 | MCU 引脚复用冲突检测 + 生成 `pin_def.h` | `knowledge/mcu_pins.json` |

## 数据来源（与 easyeda 结合）

三种输入任选其一，审查引擎与输出完全相同：

| 方式 | 命令 | 说明 |
|------|------|------|
| ① 直接给嘉立创工程（推荐，离线） | `analyze.py --project 工程.eprj3` | 离线解析工程，自动提取网表+BOM，无需打开编辑器 |
| ② easyeda-cli 从编辑器导出 | `export_from_eda.py --session <id> --out eda_export` | 需编辑器打开工程；导出网表/PNG 再分析 |
| ③ 手动导出 | `analyze.py --netlist x.net --bom y.csv` | 用户自行从 EDA 菜单导出网表/BOM |

> 环境检测：`bash scripts/detect-easyeda-cli.sh --doctor`（内嵌，识别 lceda-pro / easyeda-pro）。
> `--project` 支持 `.eprj3` 文件夹工程或解析后 JSON；MCU 型号对应 `knowledge/mcu_pins.json`。

## 一键运行（可复现、确定性）

```bash
# ① 工程直接审查（与 easyeda 结合的主用法）
python scripts/analyze.py --project examples/demo_project.json --mcu STM32F103C8 --out examples/out_project

# ③ 网表 + BOM 审查
python scripts/analyze.py --netlist examples/demo_netlist.net --bom examples/demo_bom.csv --mcu STM32F103C8 --out examples/out
```

输出：`report.md`（分级问题报告）+ `pin_def.h`（协同头文件）。

### 脚本清单

| 脚本 | 作用 |
|------|------|
| `eda_source.py` | 工程(.eprj3/JSON) → 审查输入(网表+BOM) 的桥 |
| `eprj3_parser.py` | 嘉立创 .eprj3 工程解析器 |
| `export_from_eda.py` | 用 easyeda-cli 从编辑器导出网表/PNG（可选） |
| `detect-easyeda-cli.sh/.ps1/.cmd` | EDA 环境检测（内嵌） |
| `netlist_parser.py` | 解析 `.net`（Protel/嘉立创风格） |
| `knowledge_loader.py` | 加载 `knowledge/` 知识库 |
| `bom_checker.py` | 基础库合规 + 平替建议 |
| `pin_checker.py` | MCU 引脚复用冲突 |
| `electrical_checker.py` | 电气排雷五项规则 |
| `pin_def_generator.py` | 生成 `pin_def.h` |
| `analyze.py` | 一键串联（支持 --project / --netlist） |

## 在 AI 客户端里使用（无需跑脚本也能用）

把 `prompts/system_prompt.md` 作为系统提示词，把 `knowledge/` 作为知识库/附件喂给
扣子(Coze)、Dify、Claude、支持 MCP 的客户端等；用户粘贴网表与 BOM 内容即可获得同款分析。
**优先让 AI 运行脚本**（结果确定、可复现），无法运行时再依据知识库推理。

## 知识库（可替换为真实数据）

| 文件 | 内容 |
|------|------|
| `knowledge/jlc_basic_parts.csv` | 嘉立创基础库元件（LCSC/参数/是否基础库）—**示例，请替换为官方基础库清单** |
| `knowledge/basic_replace_map.csv` | 非基础库 → 基础库平替映射 |
| `knowledge/mcu_pins.json` | MCU 引脚复用表（STM32F103C8 / STC32G / TC264 子集） |
| `knowledge/electrical_rules.json` | 电压/线宽/压差/天线/反馈等规则与阈值 |

## 真实工程验证（"埋雷"用例）

`examples/demo_netlist.net` + `examples/demo_bom.csv` 故意埋了多处坑，运行结果（见 `examples/expected_report.md`）：

- 🔴 **C5 10uF/16V** 处于 **VM_24V(24V)** 网络 → 耐压裕量不足，**击穿风险**，建议 50V/1206。
- 🔴 **U1 PA9** 被用于 ADC 采样，但 PA9 复用为 **USART1_TX** → 引脚冲突，建议换脚。
- 🔴 **U1 PB1**（仅 ADC9）被用作电机 PWM → 冲突。
- 🔴 **VM_24V** 线宽 **0.25mm<1.5mm** → 大电流走线过细。
- 🔴 **C5 / R2** 为非基础库 → 贴片附加费 + 平替建议（10uF→0805 C19702；10k 0402→0603 C22843）。
- 🟡 **AMS1117** 5V→3.3V 压差 1.7V、0.5A→**0.85W 过热**；NRF 天线净空；DCDC FB 布局提醒。
- 协同输出：`#define MOTOR_PWM PA8` 等 pin_def.h 宏。

实测：**6 ERROR / 4 WARN**，覆盖全部埋雷点。

## 边界

- 不臆造器件参数；不确定时请用户提供数据手册/规格。
- 不修改 EDA 画布，只分析用户导出的网表/BOM。
- 知识库为**可替换示例**，接入真实嘉立创基础库/数据手册后效果更佳。
- 电气"布局类"规则（天线净空、DCDC 反馈、线宽）在网表阶段只能给出**提醒/校验**，最终以 PCB 复核为准。