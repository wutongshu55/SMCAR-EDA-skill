# 智能车「老司机」——基于嘉立创EDA的硬件设计与调试辅助 Skill

**参赛话题：#嘉立创EDA AI生态热身赛**

> 面向全国大学生智能车竞赛（及复杂嵌入式比赛）的硬件选型、原理图设计、PCB 布线与实车排雷。
> 本 Skill 实质接入嘉立创EDA工程（`.eprj3` / 真实导出网表），由宿主大模型驱动，纯脚本+知识库可复现，
> 覆盖「引脚冲突—电路生成—DFM避坑—联调Debug」四件套，并一键产出《硬件排查测试报告》与实时进度页。

## 一、场景与痛点
- **引脚打架/芯片配错**：易把 ADC 通道与外部晶振复用，或给 LDO 分配超大压差（发热烧毁）。
- **玄学电路门槛高**：电磁门微弱信号调理（运放+PGA+阻容）算错直接解不出信号。
- **上电即炸**：打样回板缺规范排查流程，盲目上电烧毁 MCU/电机驱动。
- **软硬割裂**：硬件画完板，软件找引脚难，故障难定位是硬件还是代码。

## 二、六大核心功能（均有可运行脚本）
| 能力 | 说明 | 脚本 |
|------|------|------|
| ① 引脚冲突自检与智能规划 | 导入工程，识别 STC32G/TC264 等引脚复用；ADC 被配给晶振/高频 PWM 直接报警并给替代引脚 | `analyze.py` / `pin_checker.py` |
| ② 经典外围电路一键生成 | 输入"7.4V转5V 2A"→推荐 TPS563201 并算反馈电阻/电感/电容；输入"电磁信号调理"→运放+PGA 参考电路 | `power_circuit_generator.py`、`signal_chain_generator.py` |
| ③ 打样前 DFM 与基础库避坑 | BOM 基础库匹配/贴片附加费、封装丝印极性检查、生成《万用表静态查短路测试清单》 | `bom_dfm_checker.py`、`bom_checker.py` |
| ④ 软硬件联调 Debug 助手 | 生成引脚映射 Markdown（供软件调用），输入"单片机一直复位"给出排查树 | `pin_mapping_generator.py`、`debug_assistant.py` |
| ⑤ **EDA 画板（原理图/布线）** | 经 easyeda-cli 打开工程 → 放置元件 → 网络标签/导线连线 → 导出 PNG，均在编辑器真实执行 | easyeda-cli + `references/eda-drawing.md` |
| ⑥ **板级测试程序生成** | 按原理图识别模块（电源/电机PWM/ADC/I2C/串口/SPI/LED），生成 C 自检程序 `board_selftest.c/.h` + `pin_def.h` | `test_program_generator.py` |

## EDA 画板能力（原理图绘制 / 布线）
本 skill **具备画板能力**：按 [`references/eda-drawing.md`](references/eda-drawing.md) 用 easyeda-cli 驱动编辑器，
真实执行「打开工程 → 放置元件 → 网络标签/导线连线 → 导出 PNG」。已在「555 呼吸灯板」上真实跑通
（清 35 个错误标签、按正确拓扑重放 41 个网络标签、TP4056 CE 接 VBUS，导出网表复验 9 网全对）。
> 前提：本机安装嘉立创EDA专业版 v4.1.70+ 并打开工程；改动前建议备份；`getNetlist` 会拖垮服务，改用 `getNetlistFile`。

## 三、统一入口 + 实时进度页
```bash
# 一条命令串起四件套，并生成《硬件排查测试报告》与 status.html
python scripts/agent.py --project "<工程.eprj3 或 工程目录>" --mcu STC32G \
    --power "5V转3.3V 500mA LDO" --signal "电磁信号调理" \
    --symptom "单片机一直复位" --ask "全面检查这块智能车主板" --out reports
# 产出：reports/硬件排查测试报告.md、reports/status.html（3s自动刷新的进度监控页）、各子报告
```
也支持单功能：`python scripts/agent.py --ask "7.4V转5V 2A"`、`--ask "帮我检查引脚冲突" --project ...` 等（关键词路由）。

## 四、项目目标要求（大赛定义）★
### 4.1 交付形态
- 一个可运行的 Skill（自然语言对话界面由宿主 Agent 提供，脚本负责确定性计算与报告）；
- 自动化生成电路脚本（电源/信号调理）；
- 一键输出《硬件排查测试报告》；
- 多个 Agent 可调用的**实时状态显示页面**（`reports/status.html`，运行中每步刷新、展示进度与结果）。

### 4.2 真实工程验证基准
- 输入用例：**第二十二届智能车电磁门检测主板**（含 STC32G 主控、OPA2350 信号调理、TPS563201 电源、DRV8701 电机驱动），
  基准文件 `examples/board22.json`（可替换为你真实的 `.eprj3` 源工程）。
- 验证流程与**本次初步版本结果**：
  1. 找出 "ADC 与晶振复用" 潜在冲突 → ✅ 检出 `P1.0 被用作 XTAL_IN，但其复用功能为 ADC8，冲突`；
  2. 计算 5V 转 3.3V LDO 散热功耗 → ✅ AMS1117：压差 1.7V × 0.5A ≈ **0.85W**（提示过热风险）；
  3. 软硬件引脚映射表与实物一致性 → ✅ 生成 `pin_mapping.md`（STC32G 引脚↔网络↔功能）与 `pin_def.h`。

### 4.3 EDA 接入方案
- **数据解析层**：解析嘉立创 `.eprj3`（JSON 结构）或经 easyeda-cli 提取真实网表，大模型做拓扑分析与引脚映射。
- **交互与生成层**：自然语言交互（宿主 Agent）→ 调用脚本计算/生成；可离线跑，也可用 CLI 直连编辑器导出。
- **知识库（RAG）**：`knowledge/` 内置基础库清单、平替映射、MCU 引脚表、电气规则（可替换为真实规格书/历年方案）。

## 使用流程（从工程到打样/联调）
以一块智能车主板为例，本 skill 的标准用法（可直接给 `.eprj3`，无需手写 JSON）：

1. **给工程**：把嘉立创 `.eprj3` 工程文件（或工程目录）交给 skill。
2. **设计审查**：`python scripts/analyze.py --project <工程.eprj3> --mcu STC32G --out report`
   → 引脚冲突 / 电气排雷 / BOM 基础库 → `report/report.md` + `pin_def.h`。
3. **经典电路**：`python scripts/agent.py --ask "7.4V转5V 2A"`、`--ask "电磁信号调理 增益100"`。
4. **DFM + 上电清单**：`python scripts/bom_dfm_checker.py --project <工程.eprj3或转换JSON> --generate-power-on-checklist`。
5. **生成板级测试程序**：`python scripts/test_program_generator.py --project <工程.eprj3> --mcu STC32G --out tests_gen`
   → 按识别到的模块生成 `board_selftest.c/.h` + `pin_def.h`，编进 MCU 工程后调用 `board_selftest_run()` 逐项自检。
6. **软硬件联调**：`python scripts/debug_assistant.py --symptom "单片机一直复位"` 出排查树；
   `pin_mapping_generator.py` 出引脚映射表给软件同学。
7. **画板/出图（可选）**：按 `references/eda-drawing.md` 用 easyeda-cli 放元件/连线/导出 PNG；PCB 布局+板框可自动，自动布线建议在 EDA 界面执行。

> 一键全流程（②~⑥）：`python scripts/agent.py --project "<工程.eprj3>" --mcu STC32G --power "5V转3.3V 500mA LDO" --signal "电磁信号调理" --symptom "单片机一直复位" --ask "全面检查" --out reports`

## 五、快速开始（直接读 .eprj3 工程）
> 直接传嘉立创 `.eprj3` 工程文件或工程目录即可——skill 会用 easyeda-cli 打开并导出**真实网表**再分析，**无需手写 JSON**。

```bash
# ① 直接审查嘉立创工程 .eprj3（推荐；自动导出真实网表）
python scripts/analyze.py --project <工程.eprj3 或 工程目录> --mcu STC32G --out report
# ② easyeda-cli 从运行中的编辑器真实导出网表后再审查
lceda-pro session list
python scripts/export_from_eda.py --session <id> --out eda_export
python scripts/analyze.py --netlist eda_export/netlist.net --mcu STM32F103C8 --out report
# ③ 手动导出网表 + BOM
python scripts/analyze.py --netlist x.net --bom y.csv --mcu STM32F103C8 --out report
```

## 六、真实接入案例（非预设，真实运行）
用 easyeda-cli **真实打开本机「555 呼吸灯板」工程并导出真实 JSON 网表**，首次审查发现连线错误（TP4056 错连、电源网缺失→不可用），
已用 EDA CLI 按正确拓扑重连并复验：真实网表 **9 个网络全部正确**（VBUS5/VCC4/VBAT4/GND13/TIMING4/LED_OUT4/DISCH3/PROG2/CONT2），
功能链路 Type-C→TP4056充电（CE接VBUS，插线即充）→锂电池→开关→NE555→LED 呼吸；原理图见 `examples/real_555/sch.png`。

## 六·五、PCB 全流程真实验证（2026-12-15）★

在 lceda-pro 4.1.105 上对「555呼吸灯板」跑通从布局到生产的整条链路（此前"自动布线 0/11 失败"的旧结论已更正：
根因为板框 `'R'` 的 y 误用底边，导致引脚全在框外 + 元件移动后未重算飞线）：

| 环节 | 结果 | 证据 |
|------|------|------|
| 布局 | 22 元件，焊盘 bbox **零重叠** | `pcb_verify.json` `component_overlaps=0` |
| 板框 | 闭合矩形 1330×952mil（33.8×24.2mm） | 引脚全在框内，`outside board outline`=0 |
| 布线 | 作业模型，49 飞线，**布通率 100%** | 180 段走线 / 19 过孔 |
| 线宽 | **电源 16mil / 信号 10mil** | 规则覆写布线前设定，先粗后细 |
| 铺铜 | GND 顶层 + 底层实心 | `pours=2` |
| DRC | **0 违规**（Clearance/Connection/Netlist 全 0） | `boolean_pass=true, detail_count=0` |
| 生产文件 | Gerber(16 文件) / 坐标(23×18) / BOM(15×10) | `examples/real_555/555_gerber.zip` 等 |

截图 `examples/real_555/pcb.png`；一键校验：`python -m unittest tests.test_pcb_verify -v`。

## 七、复现与测试
> 一键自检（真实逐个运行各功能，输出 PASS/FAIL）：
> ```bash
> python scripts/selfcheck.py --eprj3 "<工程.eprj3>"   # 有编辑器时；省略 --eprj3 则只测内置用例
> ```

```bash
python -m unittest discover -s tests -v        # 26 用例（8 文件，含 PCB 全流程证据校验 + 交付合规自检）
python scripts/agent.py --project "<工程.eprj3>" --mcu STC32G --power "5V转3.3V 500mA LDO" --signal "电磁信号调理" --symptom "单片机一直复位" --ask "全面检查" --out reports
```

## 八、目标验收表
| # | 验收要求 | 本实现 | 验证方式 | 状态 |
|---|---------|--------|----------|------|
| 1 | 赛事期间新立项、原创 | 本项目赛事期间新开发 | `DEVLOG.md` + git | ✅ |
| 2 | 实质接入嘉立创EDA工程，非预设 | `.eprj3`/JSON 离线接入 + easyeda-cli 真实导出 + **PCB 全流程实跑** | `examples/real_555/`（含 pcb_verify.json / Gerber）、`board22.json` | ✅ |
| 3 | 真实功能、可复现可测 | 功能脚本 + **26 用例全绿** + PCB 实跑证据 | `python -m unittest discover -s tests` | ✅ |
| 4 | 仓库 + 中文README + 验收表 + ≥3测试 | 本README + 验收表 + `tests/`(8 文件 26 用例) | 本仓库 | ✅ |
| 5 | 完整演示视频 | `video.md` 脚本 | 按脚本录屏 | ⏳ |
| 6 | 连续开发记录 | git 里程碑 + `DEVLOG.md` | `git log` | ✅ |

## 九、演示视频
见 [`video.md`](video.md)。视频发布简介同样保留参赛话题：**#嘉立创EDA AI生态热身赛**。

## 十、目录结构
```
smartcar-hw-assistant/
├── SKILL.md  README.md  DEVLOG.md  video.md  requirements.txt  .gitignore
├── prompts/system_prompt.md
├── knowledge/        # 基础库/平替/MCU引脚/电气规则
├── scripts/          # agent.py(统一入口) + 四大功能脚本 + 解析/EDA桥
├── tests/            # 8 文件 26 用例（含 PCB 全流程证据校验 + 交付合规自检）
└── examples/         # board22.json + real_555(网表/原理图PNG/PCB截图/pcb_verify.json/Gerber/BOM/坐标) + demo_*
```

## 十一、边界与许可
- 不臆造参数，缺信息请补数据手册；只分析导出的工程/网表/BOM，不改画布；布局类规则以 PCB 复核为准。
- 开发记录见 [`DEVLOG.md`](DEVLOG.md)；许可证 MIT。

---
`#嘉立创EDA AI生态热身赛`