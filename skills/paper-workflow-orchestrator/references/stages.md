# 分阶段操作

从赛题项目根执行。将 `<SKILL_ROOT>` 替换为已加载 Skill 文件夹的父目录绝对路径。以入口指定的停止点为准，完成当次交付即停。`review` 到 S1，`analysis` 到 S6，`short-report` 与 `competition` 到 S8。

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

`analysis` 到此交付。列出结论、单位、可复算命令、每问来源表与关联损失，指向 `paper_output/handoff/HANDOFF.md`。需要独立换数时另交从原件计算的脚本。

## S7 正式写作

由 `paper-formal-writer` 统一主笔，按其说明先核对比赛篇幅和格式要求。默认按完整章节写作，允许多轮。短报告需用户明确要求，在下方第二条命令加 `--delivery short-report --scope-reason "实际用途"`。篇幅下限按用户约定设置。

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
