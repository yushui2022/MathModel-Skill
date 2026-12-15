---
name: paper-workflow-orchestrator
description: "编排完整的数学建模工作流，从赛题与附件出发依次完成输入预检、题意分析、模型路线、数据与图表、代码与真实运行、证据门禁、正式写作与 Word/PDF 检查。当用户要做完整篇数学建模论文、需要从零跑通或从中断处续跑整个流程时使用。"
compatibility: "Requires Python 3.11-3.12 with requirements.txt installed; LibreOffice required for final PDF render QA; scipy optional for optimization."
---

# MathModel Standard 工作流

从赛题项目根目录运行命令。将 `<SKILL_ROOT>` 替换为当前 Skill 文件夹的父目录绝对路径，保留引号。安装文件保持只读，赛题产物放在 `paper_output/`。

用户要求完整论文时，按 S0–S8 执行。若只要审题、核对附件或某个局部结果，在约定范围停下，给出已验证结果、产物位置和未完成项。只读取当前阶段相关的 Skill 与参考资料。

## 启动与续跑

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/preflight_check.py"
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/workflow_guard.py" --status
```

查看 `paper_output/qa/workflow_guard_report.json` 的 `current_step`、`next_step`、`failures`、`recommended_skill` 和 `next_action`。`--status` 是诊断命令，退出码 0 也可能表示项目未完成。处理首个失败阶段，保留仍有效的上游产物。每次交接后重新查状态，再运行

```bash
python "<SKILL_ROOT>/context-memory-keeper/scripts/update_workflow_memory.py"
```

中断后参考 `paper_output/context/workflow_memory.json`，以当前文件的哈希和检查报告为准。多次预检相同输入会保留原清单。不要为恢复进度反复执行清洗或生成脚手架。

## 从题面到可计算的问题

| 阶段 | 使用的 Skill 和核心判断 | 检查的产物（相对 `paper_output/`） |
| --- | --- | --- |
| S0 准入 | 检查 `problem_files/`、依赖和版本。只安装一套 Standard。区分题面、原始数据、提交模板、不可读和未分类附件。首次建立目录时运行下方布局脚本。 | `preflight_report.json`、`input_manifest.json`、`OUTPUT_LAYOUT.md` |
| S1 审题 | `problem-doc-model-selector` 对照原件核实每问的目标、单位、约束与附件。提取不完整时按该 Skill 复核。 | `step1/problem_analysis.json` 和 A/B/C/D |
| S2 路线 | `modeling-paper-rubric-and-model-selector` 逐问指定来源文件、工作表、字段、基线和验证方法。仅在确实需要外部资料时用 `authoritative-data-harvester`，记录来源。 | `plan/model_route.json`、`plan/rubric_alignment.json`、`plan/scoring_strategy.md` |
| S3 导入 | `data-cleaning-and-visualization` 对照原表抽查值、空值、编号和单位。多表题明确主表、辅助表和关联条件。用户只需计划时用 `--plan-only`。 | `data_cleaned/load_report.json`、`data_cleaned/cleaning_report.json`、`plan/data_plan.json`、`plan/visualization_plan.json`、`figure_index.json` |

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/prepare_output_layout.py"
```

不要从表序猜数据用途。`needs_binding` 时修复 `model_route.json`，重建计划即可。需要先核对数字时，将独立复算代码放在 `code/qa/`，区分核对结果和正式实验。

## 从模型到证据

- **S4** 使用 `model-code-and-result-generator` 在 `code/modeling/` 生成脚手架并改写每问的代码。对照题意检查目标、约束、划分和数据可用时点。多表连接须检查键、匹配数和行数变化。
- **S5** 实际执行统一入口，核对 `results/run_manifest.json`、`model_results.json`、`metrics.json`、`conclusions.json`、表格和图。数据画像、探索图和占位结果不能当实验。保留失败记录，禁止虚构数值、来源、引文或通过状态。
- **S6** 使用 `quality-assurance-auditor` 执行正式检查。只有 `qa/evidence_gate_report.json` 为当前策略的 PASS 且输入未变时才进入写作。

```bash
python paper_output/code/modeling/run_modeling.py
python "<SKILL_ROOT>/quality-assurance-auditor/scripts/evidence_gate.py" --mode official
```

## S7 正式写作

由 `paper-formal-writer` 统一主笔，按其说明先核对比赛篇幅和格式要求。默认按完整章节写作，允许多轮。短报告需用户明确要求并给出范围理由。

```bash
python "<SKILL_ROOT>/paper-formal-writer/scripts/build_paper_outline.py"
python "<SKILL_ROOT>/paper-formal-writer/scripts/prepare_authoring.py" --mode auto
```

按 `plan/writing_plan.json` 和 `context/authoring_state.json` 写作并用 `validate_authoring.py --section` 逐章审计。关键数值用 `.claims.json` 关联证据。检查每张图表的来源、引用和解释。正文不写工程流程。

全局稿同类问题连续两次失败转为章节写作。只有 `qa/repair_queue.json` 排入 `micro-repair` 时才用 `paper-micro-unit-generator` 修补指定位置。第三次同类失败按主笔规则报告阻塞，不自动切换版本。

全部通过后合并章节并检查组装稿。

```bash
python "<SKILL_ROOT>/paper-formal-writer/scripts/assemble_sections.py"
python "<SKILL_ROOT>/paper-formal-writer/scripts/validate_authoring.py" --assembled
```

通读 `drafts/assembled_draft.md`，统一推导、符号、叙述和结论，改写为 `final_paper_source.md` 并同步数值绑定。不能原样复制或用 quickstart、legacy 草稿替代。

## S8 交付

```bash
python "<SKILL_ROOT>/paper-formal-writer/scripts/validate_authoring.py" --final
python "<SKILL_ROOT>/paper-formal-writer/scripts/format_formal_docx.py"
python "<SKILL_ROOT>/paper-formal-writer/scripts/check_paper_format.py" --render required
```

核对 `final_paper.docx` 的可编辑 OMML 公式、`qa/rendered/final_paper.pdf` 的实际排版及 `format_check_report.json`。仅在正式渲染和最新全流程状态通过后交付终稿。上游输入、代码或证据变化后，重新计算或审计受影响的阶段，禁止手改通过报告。
