---
name: "data-cleaning-and-visualization"
description: "清洗原始数据并生成论文级图表，处理缺失值、异常值、单位与格式不一致，产出加载报告、数据计划、图表索引、可复现的图文件与图注。当用户提供 csv 或 xlsx 原始附件需要清洗、需要为某一问画图或补图注、或数据与可视化计划待执行时使用。"
metadata:
  compatibility: "Requires Python 3.11-3.12 with numpy, pandas, matplotlib, seaborn, openpyxl and xlrd; Pillow needed for figure checks; LibreOffice not required."
---

# S3 附件核对与图表计划

从赛题项目根目录运行命令。将 `<SKILL_ROOT>` 替换为当前 Skill 文件夹的父目录绝对路径，保留引号。安装文件保持只读，赛题产物放在 `paper_output/`。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --skill data-cleaning-and-visualization
```

若未通过，按 `paper_output/qa/workflow_guard_report.json` 修复前置阶段。只做用户要求的部分，完整项目由 `paper-workflow-orchestrator` 编排。

## 导入一次，逐问核对

先读 `input_manifest.json`、`step1/problem_analysis.json` 和 `plan/model_route.json`。根据题面核对哪些表来自真实观测，哪些只是说明、测试记录或提交模板。多表题先按[数据导入与选表规则](references/data-integrity.md)填写路线中的 `data_source`、`sheet`、`required_fields` 和必要的 `additional_sources`。

只需数据和计划时运行

```bash
python "<SKILL_ROOT>/data-cleaning-and-visualization/scripts/run_pipeline.py" --plan-only
```

该命令依次调用 `robust_loader.py`、`clean_data.py`、`build_data_visualization_plan.py`。需要探索图时可以去掉 `--plan-only`。已有当前导入且只改路线时，单独运行最后一个脚本，保留原批次。避免用草图覆盖已纳入正式实验的图和索引。

## 检查实际产物

1. **诊断**。在 `data_cleaned/load_report.json` 查看跳过的附件、编码、分隔符和各表表头。核对清单与原件，不把抽样行数当样本量。默认模式缺少清单会停止。`--input-dir` 仅供单独排查。
2. **保真导入**。从 `data_cleaned/cleaning_report.json` 的 `datasets` 找到每个来源和工作表对应的 `cleaned_output`。抽查首尾、缺失值、零值和带前导零的编号。查看 `parsing.display_hints` 中的百分比和补零格式。遇到公式、错误单元格、合并表头、嵌套数据或单位歧义，查阅[专用读取与统计预处理](references/data-integrity.md)，避免默认填补、去重或忽略坏行。
3. **逐问复核**。在 `plan/data_plan.json` 检查 `question_links[].inputs`，与 `plan/visualization_plan.json` 的每问来源互证。`needs_binding` 表示匹配不唯一、找不到来源或列名有误。修正路线后重建计划，不手改哈希。编号候选只供复核，不能自动当成连续变量。
4. **数值抽查**。用原件中可直接复算的小计、行数或边界值作对照。多表连接检查键是否唯一、未匹配及行数膨胀。把可重复的检查写入 `code/qa/`，记录核对口径和发现的差异。无法从原件判断且会改变结论时再向用户询问。

## 图表的用途

`visualize_data.py` 为当前导入生成分布和相关性草图。`generate_paper_figures_from_plan.py` 根据计划生成预览及 `figure_index.json`。两者仅用于探索。改绘样式可参考 `paper_figure_templates.py`。

S3 的 `needs_review`、`placeholder` 和字段画像不能进入正式结论。预测、残差、权重、排序、敏感性和模型比较图需要真实实验输出。S4–S5 在赛题代码中绘制正式图表，加入该问运行的 `output_artifacts`，再建立正式索引并检查图文一致性。

## 交接与恢复

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --status
python "<SKILL_ROOT>/context-memory-keeper/scripts/update_workflow_memory.py"
```

续跑时核对 `paper_output/context/workflow_memory.json` 与最新检查报告。以当前文件和检查结果为准。
