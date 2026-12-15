---
name: "quality-assurance-auditor"
description: "审计建模证据链与论文质量，检查指标与声明是否绑定、图表是否可读取并对应真实运行、结论是否有证据支撑，产出可追踪的审计报告。当运行证据需要放行判定、章节或全文需要质量复核、或用户要求验收与查漏洞时使用。"
metadata:
  compatibility: "Requires Python 3.11-3.12 with Pillow for figure checks and pypdf for PDF extraction; LibreOffice not required."
---

# S6 证据审计与论文复核

从赛题项目根目录运行命令。将 `<SKILL_ROOT>` 替换为当前 Skill 文件夹的父目录绝对路径，保留引号。安装文件保持只读，赛题产物放在 `paper_output/`。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --skill quality-assurance-auditor
```

若未通过，按 `paper_output/qa/workflow_guard_report.json` 修复前置阶段。只做用户要求的部分，完整项目由 `paper-workflow-orchestrator` 编排。

## 正式写作前

```bash
python "<SKILL_ROOT>/quality-assurance-auditor/scripts/evidence_gate.py" --mode official
```

读取 `qa/evidence_gate_report.json` 和 `.md`。核对 `status`、`failures`、`warnings`、逐问结果及 `input_hashes`。策略 `policy_version=3` 要求完整工作流提供当前的导入、诊断与逐问计划，旧版 PASS 需重新审计。不得手改通过记录、补签哈希或虚构分数。

| 检查 | 失败后的处理 |
| --- | --- |
| 原题和数据 | 核实分问、公式、单位、附件角色、工作表、字段、合计与样本数。清单变动回 S0，题意不全回 S1，选表与导入问题回 S2–S3。 |
| 运行记录 | 核对 `execution_provenance`、`results/run_manifest.json`、脚本和输入输出。1.1 还校验本次运行 ID 及四份共享结果契约。旧 1.0 的警告应保留。需要重算时回 S4–S5。 |
| 指标与结论 | 按问核对摘要、有限数值、单位、测试范围及来源表。状态仅接受 `computed`、`verified`、`validated` 或 `PASS`，忽略大小写。两个状态字段同时存在时都应通过。 |
| 图表 | 核对运行产物及哈希。图片要可解码，表格需可读且有表头和数据行。缺失、占位或探索图不能升级成正式证据。还要看坐标轴、图例、实际数值与正文是否一致。 |

## 脚本无法代替的检查

- 从原题反查每问有无遗漏、目标方向是否正确、约束与单位是否与实现一致。挑一处关键数字独立复算。出现差异时指出受影响的结论、具体文件、位置和修正方法。
- 对照相同划分上的基线。核查数据泄漏、零分母、未匹配样本和分组差异。优化结论要区分可行解与最优性依据。敏感性结论必须对应真实扰动实验。
- 复核文稿时检查推导、引用、图表解释和结论的对应关系。模板填充、机械重复、未核实的引文或以附录替代推导均需返修。用户提供评分表时逐条给依据，缺少可核查标准时不报主观总分。

## 放行与边界

只有本次正式审计通过且输入仍一致时，才由 `paper-formal-writer` 进入 S7。`paper-micro-unit-generator` 只能处理已排队的局部修复。交付前仍要完成 S7 全文审计和 S8 的 `check_paper_format.py --render required`，核实 `format_check_report.json`、Word 原生公式和实际 PDF 版面。

`pipeline.py`、`tasks.json` 和 `evidence_gate.py --mode quickstart` 只供旧流程或安装演练。它们的警告和草稿不能替代正式审计。审计通过只能说明相应检查已通过，数学合理性仍需对照原件验证。

## 交接与恢复

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --status
python "<SKILL_ROOT>/context-memory-keeper/scripts/update_workflow_memory.py"
```

续跑时核对 `paper_output/context/workflow_memory.json` 与最新检查报告。以当前文件和检查结果为准。
