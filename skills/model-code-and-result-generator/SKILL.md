---
name: "model-code-and-result-generator"
description: "按已确定的模型路线为每一问生成可运行代码，并沉淀结果证据契约、评价指标、结构化结论与论文表格。当模型路线已定、需要编写并真实运行各问求解代码、或运行结果需要可核验的契约记录时使用。"
metadata:
  compatibility: "Requires Python 3.11-3.12 with numpy and pandas; scipy optional for linear and integer optimization; LibreOffice not required."
---

# S4–S5 建模代码与真实运行

从赛题项目根目录运行命令。将 `<SKILL_ROOT>` 替换为当前 Skill 文件夹的父目录绝对路径，保留引号。安装文件保持只读，赛题产物放在 `paper_output/`。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --skill model-code-and-result-generator
```

若未通过，按 `paper_output/qa/workflow_guard_report.json` 修复前置阶段。只做用户要求的部分，完整项目由 `paper-workflow-orchestrator` 编排。

## 编写每问的求解代码

读取 `plan/model_route.json`、`data_plan.json` 和 `visualization_plan.json`，确认每问目标、来源、字段、单位、约束与验证方案。先核对已有的 `code/modeling/`，避免覆盖人工修改。

```bash
python "<SKILL_ROOT>/model-code-and-result-generator/scripts/build_result_contracts.py"
```

脚本在 `code/modeling/` 生成 `run_modeling.py`、`result_contract_io.py`、工具模块和各问 `q*_model.py`。自动文件首行含生成标记，改写为赛题代码时移除标记，生成器会保留不含标记的文件。旧版保留代码需自行核对输入与运行记录是否适配。

- 从最新 `data_cleaned/cleaning_report.json` 选择数据。使用[当前数据与基线工具](references/modeling-tools.md)的 `load_current_dataset`，按原始 `data_source` 和 `sheet` 读取。不要按文件顺序选表或扫描历史批次。
- 单表脚手架不自动连接数据。出现 `additional_sources` 时，逐表加载并在赛题代码中实现关联，验证键、对应关系和未匹配行。`no_table_reason` 对应的问题须自行实现题面参数及其校验。
- 回归或预测明确目标、特征、训练/测试行与可用时点。时间切分、滚动回测、分组验证和线性/整数优化参阅[实验验证工具](references/experiment-validation.md)。训练内拟合预处理。独立复算约束、整数性和目标值，区分可行、数值最优与严格证明。
- 分类、聚类、评价和仿真脚手架只提供起点。替换代理标签和示意算法，用题目对应的指标、对照和实际扰动检查模型。参考[建模结果规范](references/modeling_result_guidelines.md)与 `result_contract_templates.py`。没有提升或求解失败时仍保留结果并说明限制。

## 执行与证据

```bash
python paper_output/code/modeling/run_modeling.py --timeout-seconds 600
```

默认每问 600 秒。单问直跑仅作调试。出现超时、失败或旧版本迁移时查阅[运行记录](references/execution-records.md)及 `results/run_logs/`。禁止并发运行同一项目。

检查本次运行实际写出的文件。路径均相对项目根目录，按 `question_id` 对齐。

| 文件 | 核对内容 |
| --- | --- |
| `results/run_manifest.json` | 1.1 账本包含当前 `run_id`、命令、脚本、输入、产物、退出码、大小、SHA-256 及四份共享契约的快照。 |
| `results/model_results.json` | 每问有结果摘要与 `execution_provenance`。用当前运行的 helper 记录来源代码与命令、退出码和 `output_artifacts`。 |
| `results/metrics.json` | 正式指标是有限 JSON 数值。按[数值结论绑定规则](../paper-formal-writer/references/metric-claims.md)记录唯一 `metric_id`、`unit`、`split`、`sample_scope` 和 `source_table`。 |
| `results/conclusions.json` | 与原问、样本范围、单位、误差及证据强度一致。不可把训练表现写成验证结果。 |
| `tables/table_index.json`、`figure_index.json` | 只纳入对应问成功运行产生、可读取且能解释的图表。用 `tables/` 和 `figures/` 下的实际文件。 |

结果需由求解代码写出，不能靠手改状态、来源或哈希升级占位结果。修复脚本、数据或参数后重新运行并通过 S6，再进入正式写作。

## 交接与恢复

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --status
python "<SKILL_ROOT>/context-memory-keeper/scripts/update_workflow_memory.py"
```

续跑时核对 `paper_output/context/workflow_memory.json` 与最新检查报告。以当前文件和检查结果为准。
