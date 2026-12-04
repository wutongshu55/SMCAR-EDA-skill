---
name: smartcar-hw-assistant
description: >-
  智能车「老司机」——基于嘉立创EDA的硬件设计与调试辅助 Skill。面向智能车竞赛等嵌入式硬件，
  实质接入嘉立创EDA工程（.eprj3 / 真实导出网表），由宿主大模型驱动，覆盖四件套：
  ① 引脚冲突自检与智能规划（ADC 被配给晶振/高频PWM时报警并给替代引脚）；
  ② 经典外围电路一键生成（DCDC/LDO 参数选型、电磁信号调理运放+PGA）；
  ③ 打样前 DFM 与基础库避坑（贴片附加费、极性、上电前万用表静态测短路清单）；
  ④ 软硬件联调 Debug（引脚映射表 + 故障排查树）。可一键输出《硬件排查测试报告》与实时进度页。
  Trigger on: "智能车","老司机","引脚冲突","ADC","晶振","电源","DCDC","LDO","7.4V转5V","信号调理","运放","PGA",
  "基础库","DFM","贴片附加费","上电清单","引脚映射","pin_def","单片机复位","故障排查","嘉立创","eprj3",".net".
  Scope: 纯脚本+知识库确定性计算与报告；自然语言交互由宿主 Agent 提供。
---
# 智能车「老司机」——硬件设计与调试辅助 Skill

把「选型/画板/打样前审查/联调排雷」做成可运行、可复现的 Skill。**实质接入嘉立创EDA工程**，不碰画布，
四大能力均可由脚本确定性执行，也可在任意 AI 客户端（扣子/Dify/Claude/MCP）由宿主模型调度。

## 四大核心能力与脚本

| 能力 | 说明 | 脚本 |
|------|------|------|
| ① 引脚冲突自检与智能规划 | 识别 STC32G/TC264 等引脚复用；ADC 配给晶振/高频PWM 报警 + 替代引脚建议 | `analyze.py`、`pin_checker.py` |
| ② 经典外围电路一键生成 | "7.4V转5V 2A"→TPS563201+反馈电阻/电感/电容；"电磁信号调理"→运放+PGA | `power_circuit_generator.py`、`signal_chain_generator.py` |
| ③ DFM/基础库避坑 + 上电清单 | BOM 基础库匹配(真实 JLCPCB Part Class)、极性、万用表静态测短路清单 | `bom_dfm_checker.py`、`bom_checker.py` |
| ④ 联调 Debug | 引脚映射 Markdown + pin_def.h；"单片机一直复位"排查树 | `pin_mapping_generator.py`、`debug_assistant.py` |

## 统一入口（含实时进度页）
```bash
python scripts/agent.py --project examples/board22.json --mcu STC32G \
  --power "5V转3.3V 500mA LDO" --signal "电磁信号调理" \
  --symptom "单片机一直复位" --ask "全面检查" --out reports
```
产出 `reports/硬件排查测试报告.md` + `reports/status.html`（3s 刷新进度监控）+ 各子报告。
单功能亦可用 `--ask` 关键词路由（如 `--ask "7.4V转5V 2A"`）。

## 数据来源（与 easyeda 结合）
| 方式 | 命令 |
|------|------|
| ① 直接审查工程（离线） | `analyze.py --project 工程.eprj3/board22.json --mcu STC32G` |
| ② CLI 真实导出网表 | `export_from_eda.py --session <id>` → `analyze.py --netlist ...` |
| ③ 手动导出网表+BOM | `analyze.py --netlist x.net --bom y.csv` |

环境检测：`bash scripts/detect-easyeda-cli.sh --doctor`（内嵌，识别 lceda-pro/easyeda-pro）。

## 验证基准（第二十二届电磁门检测主板）
`examples/board22.json`（STC32G/OPA2350/TPS563201/DRV8701）：
- 检出 `P1.0 被用作 XTAL_IN 但复用 ADC8` 冲突；
- 5V→3.3V LDO 散热 ≈ **0.85W**；
- 生成 STC32G 引脚映射表与 pin_def.h。

## 真实接入（非预设）
用 easyeda-cli 真实打开本机「555 呼吸灯板」工程导出真实 JSON 网表，修复连通后复验 **9 网全对**（Type-C→TP4056充电→锂电→开关→NE555→LED）。见 `examples/real_555/`。

## 脚本清单
`agent.py`(统一入口) · `eda_source.py` `eprj3_parser.py` `export_from_eda.py`(EDA 接入) ·
`netlist_parser.py` `knowledge_loader.py` · `analyze.py` `bom_checker.py` `pin_checker.py` `electrical_checker.py` ·
`pin_def_generator.py` · `power_circuit_generator.py` `signal_chain_generator.py` `bom_dfm_checker.py`
`pin_mapping_generator.py` `debug_assistant.py` · `detect-easyeda-cli.*`

## 安装
把整个目录拷到宿主 Agent 的 skills 目录（如 `~/.claude/skills/smartcar-hw-assistant/`）。宿主模型驱动，无需配置 API Key。

## 边界
不臆造参数；只分析导出的工程/网表/BOM，不改画布；布局类规则以 PCB 复核为准；知识库为可替换示例。