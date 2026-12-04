# SmartCar-HW-Assistant — 智能车硬件「排雷」与协同专家

**参赛话题：#嘉立创EDA AI生态热身赛**

> 全国大学生智能车竞赛 · 打样前审查 / 设计复盘 / 软硬件交接 Skill
> 实质接入嘉立创EDA工程：直接读取嘉立创专业版工程 / 真实导出的 JSON 网表，做 BOM 基础库合规、
> 电气排雷、MCU 引脚冲突检测，并生成 `pin_def.h`。不碰画布、纯脚本+知识库，可在任意 AI 客户端复用。

## 一、场景与痛点
- **引脚冲突**：STM32/STC/TC264 引脚复用多，易把 ADC 脚分给电机 PWM、串口占用晶振脚。
- **选型不省钱**：大量"扩展库"元件，嘉立创 SMT 贴片附加费飙升。
- **软硬脱节**：画完板，软件同学只能对着 PDF 逐个找引脚，效率低且易错。

## 二、核心能力
| 分类 | 检测 |
|------|------|
| BOM 合规 | 非嘉立创基础库元件（直接读真实 `JLCPCB Part Class`：Basic/Preferred vs Extended）、同参数基础库平替 |
| 电气排雷 | 电容耐压裕量、大电流网络线宽(≥1.5mm)、LDO 压差过热、天线净空、DCDC 反馈布局 |
| 软硬协同 | MCU 引脚复用冲突、`pin_def.h` 一键生成 |

## 三、数据来源（与 easyeda 结合，三种任选）
```bash
# ① 直接审查嘉立创工程（离线，推荐）
python scripts/analyze.py --project <工程.eprj3 或 JSON> --mcu STC32G --out report
# ② 用 easyeda-cli 从运行中的编辑器真实导出网表后再审查
lceda-pro session list
python scripts/export_from_eda.py --session <id> --out eda_export
python scripts/analyze.py --netlist eda_export/netlist.net --mcu STM32F103C8 --out report
# ③ 手动导出网表 + BOM
python scripts/analyze.py --netlist x.net --bom y.csv --mcu STM32F103C8 --out report
```

## 四、真实接入案例（非预设，真实运行）
用 easyeda-cli **真实打开本机「555 呼吸灯板」工程并导出真实 JSON 网表**（`examples/real_555/netlist.net`）。
初次审查发现板子连线错误（TP4056 错连、电源网缺失→不可用），已用 EDA CLI **按正确拓扑重连**并复验：
- 真实网表复查 **9 个网络全部正确**：VBUS5 / VCC4 / VBAT4 / GND13 / TIMING4 / LED_OUT4 / DISCH3 / PROG2 / CONT2
- 功能链路：Type-C → TP4056 充电（CE 接 VBUS，插线即充）→ 锂电池 → 开关 → NE555 无稳态 → R14 → LED 呼吸
- 原理图：`examples/real_555/sch.png`
- 审查结果：0 ERROR / 15 WARN（14 元件均为扩展库，贴片费高）

## 五、复现与测试
```bash
# 全部单元测试（5 文件 14 用例，零第三方依赖）
python -m unittest discover -s tests -v
# 复现真实接入样例
python scripts/analyze.py --netlist examples/real_555/netlist.net --mcu STM32F103C8 --out examples/real_555/out
```

## 六、目标验收表（对应比赛要求）

| # | 验收要求 | 本实现 | 验证方式 | 状态 |
|---|---------|--------|----------|------|
| 1 | 赛事期间新立项、原创 | 本项目为赛事期间新开发 | `DEVLOG.md` + git 记录 | ✅ |
| 2 | 实质接入嘉立创EDA工程，非预设 | 支持 `.eprj3`/JSON 离线接入 + easyeda-cli 真实导出；**已真实打开 555 工程导出并修复连通** | `examples/real_555/`（真实网表+PNG） | ✅ |
| 3 | 真实功能、可复现可测 | 零依赖脚本 + 知识库；14 用例全绿 | `python -m unittest discover -s tests` | ✅ |
| 4 | GitHub 公共仓库 + 中文README + 验收表 + ≥3测试 | 本README + 本验收表 + `tests/`(5文件14用例) | 本仓库 | ✅ |
| 5 | 完整演示视频（场景/操作/结果） | `video.md` 演示脚本 | 按脚本录屏 | ⏳ 录制中 |
| 6 | 从启动起连续开发记录 | git 里程碑提交 + `DEVLOG.md` | `git log` | ✅ |

## 七、演示视频
演示脚本见 [`video.md`](video.md)（3–5 分钟：EDA 真实导出网表 → 跑分析 → 看报告/引脚冲突/pin_def → 跑测试全绿）。
视频发布简介同样保留参赛话题：**#嘉立创EDA AI生态热身赛**。

## 八、目录结构
```
smartcar-hw-assistant/
├── SKILL.md  README.md  DEVLOG.md  video.md  requirements.txt  .gitignore
├── prompts/system_prompt.md         # 可直接粘到扣子/Dify/Claude
├── knowledge/                       # 基础库/平替/MCU引脚/电气规则（可替换真实数据）
├── scripts/                         # eda_source/eprj3_parser/export_from_eda + 解析/检查/生成
├── tests/                           # 5 文件 14 用例（unittest）
└── examples/
    ├── real_555/                    # ★真实工程导出的真实网表 + 修复后 PNG + 审查输出
    ├── demo_netlist.net demo_bom.csv demo_project.json
    └── expected_report.md out/ out_project/
```

## 九、验证用例（埋雷，可复现）
`examples/demo_netlist.net` + `demo_bom.csv`（STM32F103C8）→ **6 ERROR / 4 WARN**：
C5 10uF/16V 在 24V 网击穿、PA9 误配 ADC（复用 USART1_TX）、PB1(仅ADC9) 当 PWM、VM_24V 线宽 0.25mm、
C5/R2 非基础库平替、AMS1117 过热、NRF 天线净空、DCDC FB；输出 `#define MOTOR_PWM PA8`。

## 十、自定义知识库
- 基础库：替换 `knowledge/jlc_basic_parts.csv`；或直接用真实网表的 `JLCPCB Part Class`（已支持）。
- 平替：在 `basic_replace_map.csv` 增补；引脚：在 `mcu_pins.json` 增补型号与 `pins`；规则：改 `electrical_rules.json`。

## 十一、边界
- 不臆造参数，缺信息请补数据手册；只分析导出的工程/网表/BOM，不改画布。
- 布局类规则（线宽/净空/反馈）在网表阶段为提醒/校验，最终以 PCB 复核为准。

## 十二、开发记录与许可
开发记录见 [`DEVLOG.md`](DEVLOG.md)；许可证：MIT。

---
`#嘉立创EDA AI生态热身赛`