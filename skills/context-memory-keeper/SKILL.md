---
name: "context-memory-keeper"
description: "维护跨会话的项目记忆，记录长期规则与当前任务清单，供后续阶段恢复上下文。当长对话需要压缩、已确认的决策与约束需要落盘、或用户要求记住或恢复之前进展时使用。"
metadata:
  compatibility: "Pure Python 3.11-3.12; no third-party packages or external tools required."
---

# 阶段快照与项目笔记

从赛题项目根目录运行命令。将 `<SKILL_ROOT>` 替换为当前 Skill 文件夹的父目录绝对路径，保留引号。安装文件保持只读，赛题产物放在 `paper_output/`。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --skill context-memory-keeper
```

若未通过，按 `paper_output/qa/workflow_guard_report.json` 修复前置阶段。只做用户要求的部分，完整项目由 `paper-workflow-orchestrator` 编排。

## 保存可恢复的状态

使用下面的交接命令重新生成 `paper_output/context/workflow_memory.json` 和同名 Markdown。它们记录当前阶段、已完成项、阻塞原因、下一步、附件与运行概况及关键文件位置。快照写入成功只表示记录已保存，应另看 `workflow.status` 和 `workflow.failures` 判断实际进度。

## 保存脚本无法重建的决定

- 用户约束、问题口径、模型取舍、来源和未决事项写在项目的 `paper_output/context/memoryskill.md`。需要时从[活动笔记模板](memoryskill.md)复制一份，保留已有项目笔记。
- 阶段结束后把过时细节移到项目的 `paper_output/context/memory_archive.md`，可参考[归档模板](memory_archive.md)。保留重要约束、可追溯路径和当前阻塞项。
- 两个安装模板均只读。不要把本题数据放进 Skill 目录，也不要往自动生成的快照里手写长期笔记。
- 恢复时先查实时状态，再读相关笔记。数据或代码已经变化时，先重新计算或验证，再使用旧结论。

## 交接与恢复

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --status
python "<SKILL_ROOT>/context-memory-keeper/scripts/update_workflow_memory.py"
```

续跑时核对 `paper_output/context/workflow_memory.json` 与最新检查报告。以当前文件和检查结果为准。
