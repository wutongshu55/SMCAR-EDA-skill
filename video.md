# 演示视频脚本（SmartCar-HW-Assistant）

> 目标时长 3–5 分钟；展示"使用场景 + 实际操作 + 运行结果"。不要求露脸/专业剪辑。

## 场景设定
> "画完智能车主板，最怕三件事：用了扩展库贴片费爆炸、ADC 脚被拿去当电机 PWM、写代码的同学找不到引脚。
> 这个 Skill 把'导出网表 → 自动排雷 → 生成 pin_def.h'一条龙做完。"

## 分镜

| 时间 | 画面 | 操作/旁白 |
|------|------|-----------|
| 0:00–0:20 | 嘉立创EDA专业版打开的真实工程（如 555呼吸灯板 / 自绘主板） | 旁白介绍痛点，展示真实原理图 |
| 0:20–0:50 | 终端 | `lceda-pro session list` 取会话 → `python scripts/export_from_eda.py --session <id> --out eda_export` 真实导出网表（可看到生成的 netlist.net） |
| 0:50–1:20 | 终端 | `python scripts/analyze.py --netlist eda_export/netlist.net --mcu <型号> --out report`，展示"分析完成：X ERROR / Y WARN" |
| 1:20–2:30 | 编辑器打开 `report/report.md` | 逐条讲：BOM 扩展库、电容耐压击穿、引脚冲突、LDO 过热、天线净空、DCDC 反馈 |
| 2:30–3:00 | 打开 `report/pin_def.h` | 展示 `#define MOTOR_PWM PA8` 等，说明软件同学可直接复制 |
| 3:00–3:30 | 终端 | `python -m unittest discover -s tests -v` 展示 14 用例全绿（可复现、可测试） |
| 3:30–4:00 | — | 收尾：三源接入（离线工程/CLI导出/手动）、可在扣子/Dify/Claude 使用、开源地址 |

## 演示要点
- **必须展示真实运行**：现场从 EDA 导出真实网表，不用预设结果。
- 展示一处"埋雷"被发现并给出修复建议（如 C5 16V 用在 24V → 换 50V/1206）。
- 展示 pin_def.h 生成，体现软硬协同价值。
- 展示测试全绿，证明可复现。

## 录制建议
- 录屏工具：OBS / Windows Xbox Game Bar（Win+G）。
- 分辨率 1080p，命令行字体调大，关键结论用箭头/高亮。