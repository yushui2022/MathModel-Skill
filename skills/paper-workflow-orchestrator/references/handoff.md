# 换数与交接

命令从赛题项目根运行。将 `<SKILL_ROOT>` 换为已加载 Skill 文件夹的父目录绝对路径。原件放 `problem_files/`。工具维护 `paper_output/handoff/`，人工稿放在 `paper_output/` 下的其他位置。

## 先核对原交付

有 `handoff/baseline.json` 时先运行

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/handoff.py" check
```

- `0 CURRENT` 表示跟踪的版本一致。`1 REVIEW_REQUIRED` 表示有待复核项，先读 `handoff/REVIEW.md`。`2` 表示操作出错，检查路径、文件、环境和运行失败信息。`check` 和 `record` 都不会执行赛题代码。
- 先看原件新增、缺失和同名改动。改名会列为删除与新增。已有 `plan/data_plan.json` 时按 `question_links[].inputs` 给出直接关联的分问。新增表、未绑定和间接依赖要逐项判断。指标、代码、图表和文稿可能受影响，旧值匹配只提供线索。
- 没有交接记录时，**若尚未换表**，核对旧结果后用下方 `record` 登记。若已经换表，有旧 `input_manifest.json` 就先预检。预检会在刷新前留住旧输入指纹和当时磁盘上的文件状态。缺旧版本时列出未知项，不能把现场文件推断成原始交付。请保留原件备份，交接记录只存原件的指纹。

## 独立入口一步复算

审阅脚本后运行。原件与指定 Python 文件复制到临时工作目录，代码以当前解释器 `-I -B` 运行，默认限时 180 秒。可用 `--timeout` 设置秒数。仅运行可信代码。临时目录用于隔开产物，**进程仍具有本机用户权限**。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/handoff.py" run --entry paper_output/code/solve.py --result paper_output/result.json
```

- 路径用相对项目根的正斜杠形式。入口自行从 `problem_files/` 读表，不依赖旧结果、同目录辅助模块或项目外的绝对路径。数字写入非空、可重复生成的 JSON。若简报给出总量、分组比例或舍入值，把这些指标也显式写进结果。程序不能根据一列分项猜测汇总口径。不要把时间戳和随机运行编号写进结果。需要同时比较表格可追加 `--also paper_output/tables/summary.csv`。附属文件同样按字节核对，重复运行时保留这些参数。
- 第一次运行可生成缺失的交付文件并登记原件指纹。若磁盘已有同名文件，脚本结果必须与它完全一致。首次简报可以先直接计算核实，再把复跑作为最后一步。交队友看 `handoff/HANDOFF.md`，注明原件、工作表、列名、单位、关联前后行数、未匹配项和独立校验。
- 换表后执行相同命令，候选交付保存在 `handoff/revisions/` 的独立目录。命令显示新旧值和待查文件。`review.json` 有全部差异和当前输入指纹。`1` 表示有变更需要处理。核对同名文件、脚本改动和候选结果的来源。切勿直接在原稿上全局替换数字。
- `.md`、`.txt`、`.tex` 支持在数值后放隐藏标记，如 `12.5<!--mm:/price/mean-->` 对应 JSON 的 `price.mean`。路径按 JSON Pointer 规则，数组下标从 0 开始。只有原数字仍等于上次对应的数值才会在副本中提出替换。百分比换算、舍入、公式、语义、排名、图表和二进制文稿仍须人工核对。建议稿保留其他手工改动，找到建议稿后继续审阅，另交更新稿。
- 允许更新活动版本时，先保存原稿，再按核对结论同步结果与受影响的交付。在同一命令末尾加 `--reviewed "本次具体核对了什么"` 重新执行。候选结果与活动文件不符时保留待复核状态。用户要求保留原交付位置不动时，另交候选和差异，**不要推进基线**。

## 分阶段工程

`preflight_check.py` 先检查旧记录，再刷新当前清单。`workflow_guard.py --status` 按已声明范围路由。重跑受影响的导入、计算和审计。仅改稿时核对引用、写作和渲染。`analysis` 到 S6 或指定报告到 S8 后，首次查状态自动登记 `results/metrics.json` 的指标 ID、值、单位及证据表。不要把依赖清洗与多模块的正式 runner 交给单脚本复跑。

```bash
python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/handoff.py" record --entry paper_output/code/modeling/run_modeling.py --result paper_output/results/metrics.json
```

后续核对完真实重算和手稿，用上方命令追加 `--reviewed "具体核对说明"` 并再查状态。`record` 只登记现场，不能代替独立复算、S6 或 S8。旧基线与复核清单在 `handoff/history/`。有意跨范围交接时，明确给出对应新入口和结果文件。复核历史不包含所有旧文件的副本，仍需自行保留人工稿。
