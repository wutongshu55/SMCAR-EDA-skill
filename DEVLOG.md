# 开发记录 (DEVLOG)

> 说明：本项目为 2026 嘉立创EDA AI 生态热身赛参赛作品，赛事期间新立项开发。
> 以下为真实开发里程碑；git 提交历史与本文件同步记录，后续持续追加，不临截止一次性上传。

## 2026-12-04
- 立项：确定"智能车硬件排雷与协同专家"方向——纯脚本+知识库，输入嘉立创导出的网表/BOM，输出审查报告与 pin_def.h。
- 实现知识库：基础库清单、平替映射、MCU 引脚表（STM32F103C8/STC32G/TC264）、电气规则。
- 实现脚本：网表解析、BOM 合规、引脚冲突、电气排雷、pin_def 生成、一键分析。
- 埋雷用例验证：STM32 网表 6 ERROR / 4 WARN（C5 击穿、PA9/PB1 冲突、线宽、非基础库、LDO、天线、FB）。
- **真实接入打通**：用 easyeda-cli 打开本机「555呼吸灯板」真实工程，真实导出 JSON 网表（43KB），
  解析器适配嘉立创专业版 JSON 网表（读真实 `Supplier Part` / `JLCPCB Part Class` / 引脚 `net`）。
  真实审查：0 ERROR / 15 WARN（整板 14 元件均为 Extended Part）。
- 测试：`tests/` 5 个文件 14 用例（unittest）全绿。
- 交付：README（含目标验收表）、演示脚本 video.md、本 DEVLOG、.gitignore。
- 待办：录制演示视频；推送到 GitHub 公开仓库。- **修复 555 呼吸灯板连线**：真实网表核查发现原有网络标签坐标错配，导致 TP4056 引脚错连（CE→DISCH 等）、
  电源网(VBUS/VCC/VBAT/GND)全部缺失，板子不可用。已用 EDA CLI 删除 35 个错误标签，按正确拓扑在每个引脚
  坐标重放 41 个网络标签（并将 TP4056 CE 改接 VBUS 实现"插 Type-C 即充电"）。重新导出真实网表复查：
  9 个网络全部正确（VBUS5/VCC4/VBAT4/GND13/TIMING4/LED_OUT4/DISCH3/PROG2/CONT2），并导出原理图 PNG。- **补全 Type-C CC 下拉（画完）**：在 J1 CC1/CC2 各加 5.1k（R5/R6）下拉到 GND，使 Type-C 充电器识别为受电端、
  输出 5V，真正实现"插 Type-C 即充电"。真实网表复查：**16 元件 / 11 网络**（新增 CC1、CC2 两网，GND 纳入 R5/R6），
  其余拓扑不变；导出 PNG。至此原理图功能完整、电气正确、可打样。- **555 板 PCB 进度**：创建并导入 PCB（16 器件全部导入、生成飞线）、自动布局完成(state=completed,100%)、
  绘制矩形板框(BOARD_OUTLINE, layer11)。自动布线 API 返回 successNetsCount=0（11 网全部失败，beta 引擎在本工程未生成铜线）；
  结论：PCB 布局+板框就绪，自动布线需在 EDA 图形界面执行或人工布线，脚本侧可继续尝试按网络分批(RoutingNets)/半自动。- **板框修正 + 布线引擎结论**：自动布局后器件原点与几何不一致，最初按元件原点画的板框偏了；已改为按**焊盘真实包围盒**
  (x702~2260, y-931~-206, 外扩60mil) 重画板框。复核 PCB 数据正常（16 器件 / 62 焊盘、焊盘网络齐全、飞线正常）。
  但自动布线经 autoRouting、startAutoRouting、按网络 RoutingNets **三种方式均 0/11 成功、0 走线**——判定为 CLI/beta
  自动布线引擎在本环境不可用（非板框/数据问题）。布线需在 EDA 图形界面执行或人工完成。
## 2026-12-15 — PCB 全流程打通（更正旧结论）
- **更正**：此前"自动布线 0/11 全失败、引擎不可用"的结论有误。真实根因：①板框 `'R'` 的 y 误按底边传入，框整体下移，布线引擎判定所有引脚在框外；②元件移动后未重算飞线。
- 修复后对「555呼吸灯板」跑通完整 PCB 链路：22 元件焊盘 bbox 零重叠布局 → 正确板框(1330×952mil) → 作业模型自动布线(49 飞线、布通率 100%、180 段/19 过孔) → 电源 16mil/信号 10mil（`overwriteCurrentRuleConfiguration` 布线前设规则，先粗后细）→ GND 双层铺铜 → **DRC 0 违规**。
- 新增「生产文件输出」：`getGerberFile`(16 层文件/ZIP)、`getPickAndPlaceFile`(23×18)、`getBomFile`(15×10)；`sys_FileSystem.saveFile` 在 CLI 会弹框，改用 File→base64 由 CLI 侧写盘。
- 测试：新增 `tests/test_pcb_verify.py`（6 用例，校验 pcb_verify.json 证据）、`tests/test_skill_docs.py`（5 用例，交付合规自检），unittest 由 15 → **26 用例全绿**。
- 证据：`examples/real_555/{pcb.png, pcb_verify.json, 555_gerber.zip, 555_pnp.xlsx, 555_bom.xlsx}`。