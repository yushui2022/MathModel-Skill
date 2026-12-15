---
name: paper-workflow-orchestrator
description: "数学建模项目总入口。按交付目标处理一次计算、队内分析、换附件后复算与文稿复核，或从赛题与附件一路完成 Word/PDF、真实运行和证据检查。当用户要做完整篇数学建模论文、从零跑通、从中断处续跑整个流程或让队友接手时使用。"
metadata:
  compatibility: "Python 3.11-3.12. Standalone replay uses the standard library plus solver dependencies. Staged workflow needs requirements.txt. Final PDF checks need LibreOffice."
---

# MathModel Standard 工作流

从赛题项目根目录运行命令。将 `<SKILL_ROOT>` 替换为当前 Skill 文件夹的父目录绝对路径，保留引号。安装文件只读，原件在 `problem_files/`，交付放在 `paper_output/`。

## 先看这次要交什么

按用户明确的用途选最短路径。文件名和交付限制以用户为准。只读当前步骤需要的资料。只有歧义会改变结果或交付要求时才询问。

| 需求 | 选择 | 停止条件 |
|---|---|---|
| 只问思路或手算核对 | 直接回答 | 口径、结果与校验，不建目录 |
| 一项具体计算、纠错或方案比较，只需结果、可复算脚本或简报 | 下方独立复算 | 原件复跑、独立校验和用户要求的文件即可 |
| 只审题、清点原件 | `review` | S1。交逐问来源、单位和疑点 |
| 团队需要完整实验、逐问证据链 | `analysis` | S6。交结果、可复算入口和交接索引 |
| 明确要求短篇 Word/PDF | `short-report` | S8。按受众和要求检查篇幅与版面 |
| 完整竞赛论文 | `competition` | S8。核对比赛规则与完整渲染 |

**换附件或接手已有项目**先看 `paper_output/handoff/`。已有记录先用 `handoff.py check`。按[换数复核](references/handoff.md)保护手工稿，报告旧值、新值、来源和未复核项。原稿、旧数字、历史检查不能直接作为新结果。

## 独立复算

直接读原件，核对表、字段、约束和单位。写一个只依赖原件的 Python 入口，生成稳定的 JSON。实际运行并用另一种算法、小计或边界条件核对。按需另写简报，指出限制。文稿引用的总量和比例也应在结果里有对应字段。交付前运行一次下列命令，路径按本题替换。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/handoff.py" run --entry paper_output/code/solve.py --result paper_output/result.json
```

只运行已审阅的可信代码。临时副本里只放原件和入口。`run` 可首次生成缺失的结果，已有文件不覆盖。简报中的重要数值可紧跟字段标记，如 `12.5<!--mm:/mean-->`，便于换数时生成建议稿。只要一次计算就到此结束，跳过下面的阶段、脚手架和记忆文件。复跑不代表模型正确或通过 S6。用户明确不允许额外文件时仅按其要求交付。

## 分阶段启动与续跑

下例用于队内分析。首次指定或更换范围时把 `analysis` 换成表中的英文选项。沿用现有范围时省去范围参数。旧项目未指定范围时按 S0–S8 诊断。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/preflight_check.py" --scope analysis
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --status
```

按[分阶段操作](references/stages.md)执行到本次停止点。预检会在刷新清单前比较新旧原件。看 `paper_output/qa/workflow_guard_report.json` 的 `stop_after`、`next_step`、`failures` 和 `next_action`。`--status` 是诊断命令，退出码 0 也可能未完成。处理首个失败阶段，保留有效产物。`SCOPE_COMPLETE` 表示达到约定停止点，勿继续下游。若 `REVIEW_REQUIRED`，先核对换数清单。需要诊断整个项目用 `--status --full`。明确要求中途某一步可直接用 `--step S3` 等检查到该阶段。

分阶段交接后重新查状态，再运行

```bash
python "<SKILL_ROOT>/context-memory-keeper/scripts/update_workflow_memory.py"
```

中断后参考 `paper_output/context/workflow_memory.json`，以当前文件哈希和检查报告为准。不要为恢复进度反复清洗或重建脚手架。
