---
name: "problem-doc-model-selector"
description: "解析赛题 PDF 或 Word 或题面文本，抽取每一问的任务、数据条件与约束，并复核公式、图片与分问标题的提取完整性。当用户提供赛题文档、需要先明确题意与分问、或题面提取结果待人工复核时使用。"
metadata:
  compatibility: "Requires Python 3.11-3.12 with pypdf and python-docx for extraction; LibreOffice not required."
---

# S1 逐问审题与原件复核

从赛题项目根目录运行命令。将 `<SKILL_ROOT>` 替换为当前 Skill 文件夹的父目录绝对路径，保留引号。安装文件保持只读，赛题产物放在 `paper_output/`。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --skill problem-doc-model-selector
```

若未通过，按 `paper_output/qa/workflow_guard_report.json` 修复前置阶段。只做用户要求的部分，完整项目由 `paper-workflow-orchestrator` 编排。

## 生成候选分析

```bash
python "<SKILL_ROOT>/problem-doc-model-selector/scripts/analyze_problem.py"
```

脚本读取 `input_manifest.json` 中的题面，复用获准附件的表头预览。查看 `step1/problem_analysis.json` 的 `documents`、`data_files`、`questions` 和 `review_requirements`。哈希不符、附件有增删或清单缺失时回到 S0。

## 对照原件修订

- 逐问列出要求交付的对象、样本范围、时间窗、目标、硬约束、单位与可验证的量。按原题编号检查漏问、重复编号、小问及跨问依赖。摘要和文本截取可能不完整，尤其要看题末和附表注释。
- 对照清单区分题面、数据、说明表、测试记录和结果模板。记录每问对应的原始相对路径 `data_source`、精确工作表名 `sheet` 和 `required_fields`。多表、格式风险和缺测定义见[附件绑定规则](../data-cleaning-and-visualization/references/data-integrity.md)。预览不代表已经核实数据口径。
- 解释变量、公式、正负号、上下标、边界和计量单位都要有出处。遇到扫描 PDF、Word 图片、嵌入公式或 OLE，查看原始页面和渲染，不能凭抽取文本补全。
- 脚本按关键词建议模型。以各问目标和可用数据校正建议，区分“预测未来”和“估计历史参数”。仅在确需补充资料时保留 `data_requirements.json` 的有效任务，注明来源与用途。题面禁止外部数据时不得启动搜索。

将修订同步到 `step1/` 下的 `A_题意对齐.md`、`B_论文大纲.md`、`C_评分点对齐表.md` 和 `D_模型路线.json`。建模方案在 S2 细化。不能用兜底 Q1 代替原题所有分问。

## 有提取风险时

`extraction_status=NEEDS_REVIEW` 时，由 Agent 逐项对照原件并修正分析。实际完成后填写核对内容，执行

```bash
python "<SKILL_ROOT>/problem-doc-model-selector/scripts/review_problem.py" --reviewer agent --note "<具体页码、核对内容与改动>" --confirm
```

记录绑定本次分析和输入。来源变动或复核内容改变后须重新检查。无法读取关键内容时说明受影响的问题和所需信息，不空签复核。仅审题时交出来源与疑点后停止。需要继续建模时转 S2。

## 交接与恢复

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --status
python "<SKILL_ROOT>/context-memory-keeper/scripts/update_workflow_memory.py"
```

续跑时核对 `paper_output/context/workflow_memory.json` 与最新检查报告。以当前文件和检查结果为准。
