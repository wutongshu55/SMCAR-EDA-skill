# 智能车硬件「排雷」与协同专家 (SmartCar-HW-Assistant)

> 全国大学生智能车竞赛 · 打样前审查 / 设计复盘 / 软硬件交接 Skill
> `#嘉立创EDA AI生态热身赛`

**实质接入嘉立创EDA工程**：可直接读取嘉立创专业版工程/真实导出的 JSON 网表，做 BOM 基础库合规、
电气排雷、MCU 引脚冲突检测，并生成 `pin_def.h`。不碰画布、纯脚本+知识库，可在任意 AI 客户端复用。

## 能力

| 分类 | 检测 |
|------|------|
| BOM 合规 | 非嘉立创基础库元件（直接读真实 `JLCPCB Part Class`：Basic/Preferred vs Extended）、同参数基础库平替 |
| 电气排雷 | 电容耐压裕量、大电流网络线宽(≥1.5mm)、LDO 压差过热、天线净空、DCDC 反馈布局 |
| 软硬协同 | MCU 引脚复用冲突、`pin_def.h` 一键生成 |

## 目录结构

```
smartcar-hw-assistant/
├── SKILL.md                      # Skill 主文件（触发 + 三源用法 + 流程）
├── README.md                     # 本文件（含目标验收表）
├── DEVLOG.md                     # 开发记录
├── video.md                      # 演示视频脚本
├── requirements.txt
├── prompts/system_prompt.md      # 可直接粘到扣子/Dify/Claude
├── knowledge/                    # 知识库（可替换真实数据）
│   ├── jlc_basic_parts.csv  basic_replace_map.csv
│   ├── mcu_pins.json        electrical_rules.json
├── scripts/
│   ├── eda_source.py  eprj3_parser.py  export_from_eda.py  detect-easyeda-cli.*
│   ├── netlist_parser.py  knowledge_loader.py
│   ├── bom_checker.py  pin_checker.py  electrical_checker.py
│   ├── pin_def_generator.py  analyze.py
├── tests/                        # ≥3 可运行测试（5 文件 14 用例，unittest）
└── examples/
    ├── real_555/netlist.net      # ★真实嘉立创工程导出的真实网表（真实接入证据）
    ├── demo_netlist.net  demo_bom.csv  demo_project.json
    └── expected_report.md  out/  out_project/  real_555/out/
```

## 快速开始（三种数据来源）

### ① 直接审查嘉立创工程（离线，推荐）
```bash
python scripts/analyze.py --project <工程.eprj3 或 demo_project.json> --mcu STC32G --out report
```

### ② 真实编辑器导出网表后审查（真实运行）
```bash
lceda-pro session list                                            # 取 sessionId
python scripts/export_from_eda.py --session <id> --out eda_export # 真实导出 JSON 网表
python scripts/analyze.py --netlist eda_export/netlist.net --mcu STM32F103C8 --out report
```

### ③ 手动导出网表 + BOM
```bash
python scripts/analyze.py --netlist x.net --bom y.csv --mcu STM32F103C8 --out report
```

## 复现与测试

```bash
# 一键跑全部测试（14 用例，零第三方依赖）
python -m unittest discover -s tests -v

# 复现真实接入样例（真实 555 工程导出的网表）
python scripts/analyze.py --netlist examples/real_555/netlist.net --mcu STM32F103C8 --out examples/real_555/out
```

## 目标验收表

| # | 验收要求 | 本实现 | 验证方式 | 状态 |
|---|---------|--------|----------|------|
| 1 | 赛事期间新立项、原创 | 本项目为赛事期间新开发 | DEVLOG.md / git 记录 | ✅ |
| 2 | 实质接入嘉立创EDA工程，非预设 | 支持 `.eprj3`/解析JSON 离线接入 + easyeda-cli 实时导出真实网表；**已用本机 555 真实工程导出 43KB JSON 网表** | `examples/real_555/netlist.net`（真实产物） | ✅ |
| 3 | 真实功能、可复现可测 | 零依赖脚本 + 知识库；14 用例全绿 | `python -m unittest discover -s tests` | ✅ |
| 4 | GitHub 公开仓库 + 中文README + 验收表 + ≥3测试 | 本README + 本验收表 + `tests/`(5文件14用例) | 见"复现与测试" | ✅ |
| 5 | 完整演示视频（场景/操作/结果） | `video.md` 演示脚本 | 按脚本录屏 | ⏳ 需录制 |
| 6 | 从启动起的连续开发记录 | git 里程碑提交 + `DEVLOG.md` | `git log` | ⏳ 从现在起持续提交 |

## 真实接入证据（非预设）

`examples/real_555/netlist.net` 由 **easyeda-cli 真实打开本机「555呼吸灯板」工程后导出**，
为嘉立创专业版 JSON 网表（v2.0.0，含 14 个元件、每脚 `net`、每件 `JLCPCB Part Class`）。
实测审查结果：**0 ERROR / 15 WARN**，真实发现"整板 14 个元件均为 Extended Part（扩展库），贴片附加费高"。

## 验证用例（埋雷，可复现）

`examples/demo_netlist.net` + `demo_bom.csv`（STM32F103C8）→ **6 ERROR / 4 WARN**：
C5 10uF/16V 在 24V 网击穿、PA9 误配 ADC（复用 USART1_TX）、PB1(仅ADC9) 当 PWM、VM_24V 线宽 0.25mm、
C5/R2 非基础库平替、AMS1117 过热、NRF 天线净空、DCDC FB；输出 `#define MOTOR_PWM PA8`。

## 自定义知识库
- 基础库：替换 `knowledge/jlc_basic_parts.csv`；或直接用真实网表的 `JLCPCB Part Class`（已支持）。
- 平替：在 `basic_replace_map.csv` 增补 From/To。
- 引脚：在 `mcu_pins.json` 增补型号与 `pins: {引脚:[功能...]}`。
- 规则：在 `electrical_rules.json` 调阈值/关键词。

## 边界
- 不臆造参数，缺信息请补数据手册。
- 只分析导出的工程/网表/BOM，不改画布。
- 布局类规则（线宽/净空/反馈）在网表阶段为提醒/校验，最终以 PCB 复核为准。

## 许可证
MIT