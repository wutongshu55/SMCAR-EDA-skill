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
- 待办：录制演示视频；推送到 GitHub 公开仓库。