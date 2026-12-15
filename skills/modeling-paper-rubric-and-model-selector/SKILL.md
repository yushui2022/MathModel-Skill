---
name: "modeling-paper-rubric-and-model-selector"
description: "按评分点组织论文结构并给出模型路线，产出论文大纲、评分点对齐表与候选模型对照实验方案。当需要在多个候选模型间取舍、需要把评分要求映射成章节结构、或模型路线尚未确定时使用。赛题原文解析由 problem-doc-model-selector 负责。"
metadata:
  compatibility: "Pure Python 3.11-3.12 for the route builder; no third-party packages or external tools required."
---

# S2 按问题选择模型与验证方法

从赛题项目根目录运行命令。将 `<SKILL_ROOT>` 替换为当前 Skill 文件夹的父目录绝对路径，保留引号。安装文件保持只读，赛题产物放在 `paper_output/`。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --skill modeling-paper-rubric-and-model-selector
```

若未通过，按 `paper_output/qa/workflow_guard_report.json` 修复前置阶段。只做用户要求的部分，完整项目由 `paper-workflow-orchestrator` 编排。

## 从审题结果建立路线

```bash
python "<SKILL_ROOT>/modeling-paper-rubric-and-model-selector/scripts/build_model_route.py"
```

以 `step1/problem_analysis.json` 的分问为准。若复核未完成，回 S1。脚本生成候选路线，不会替你决定最合适的模型。重新生成前保留已人工修订的内容。

在 `plan/model_route.json` 中逐问确认目标、可用信息、假设、单位、约束、基线和主模型。说明用哪个实验区分方案，结果不支持改进时保留原结论或较简单的基线。同步 `plan/rubric_alignment.json` 和 `plan/scoring_strategy.md`，让每个评分要求都能定位到章节和具体表格、图或检验。

## 每问明确用哪份数据

- `data_source` 填原始项目相对路径，`sheet` 填原表名。`required_fields` 列原始列名。脚本从 S1 复制这些字段，也可在路线里补充。不要填某次清洗的随机目录。
- 多表题用 `additional_sources` 记录辅助表，写明关联键、基数和未匹配处理。纯理论问题可填 `no_table_reason`。结构与例子见[逐问选表](../data-cleaning-and-visualization/references/data-integrity.md)。
- 表名相似时先核对用途，再定模型。不能把用于提交的空表、试填示例、预测时不可得的信息作为训练数据。

## 选择能检验的方案

| 任务 | 基线与检验 |
| --- | --- |
| 预测、回归 | 用训练均值、末值或简单回归作对照。按时间或主体隔离留出集，逐折拟合预处理，保存逐样本误差。有零值时避免直接使用 MAPE。 |
| 分类、识别 | 对照多数类或逻辑回归。按误判成本选择指标，在验证集选阈值，报告测试集混淆矩阵与分组表现。 |
| 评价、排序 | 明确正负向和权重来源。以等权为对照，扰动权重、归一化和缺测处理，检查名次逆转。 |
| 优化、调度 | 先给可行策略，再定义目标方向、变量域、边界和约束。独立复算目标与违例，能穷举时校验小规模算例。可行解不能直接称最优。 |
| 聚类 | 对照简单分组或不同簇数，改变初始化、样本或尺度检查稳定性，解释群体差异。 |
| 机理、仿真 | 检查单位、守恒与极端情景，分开校准和验证。对关键参数做实际扰动，给出失效条件。 |

比较时固定样本、指标方向、资源预算与预处理条件，记录实际差异和适用边界。若用户提供 `paper_prompt_text` 或 `paper_prompt_path`，按其要求组织章节。否则可参照[论文结构建议](references/paper_prompt_default.md)。以本题和比赛要求为准，不预填结果或套用固定问题数量。下一阶段为 S3。

## 交接与恢复

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --status
python "<SKILL_ROOT>/context-memory-keeper/scripts/update_workflow_memory.py"
```

续跑时核对 `paper_output/context/workflow_memory.json` 与最新检查报告。以当前文件和检查结果为准。
