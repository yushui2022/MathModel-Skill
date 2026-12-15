# Standard 通用包安装指南

Standard 2.4 开发版只提供一个 MathModel-Skill-Standard.zip。Skill 内容不区分平台，只有安装位置不同。其他 edition 仍使用各自分支的安装说明。本开发版尚无正式 Release。

## 首次安装

需要 Python 3.11 或 3.12。安装器只使用标准库，不联网、不自动安装依赖、不写用户全局目录。

1. 下载通用 ZIP 和 SHA256SUMS.txt，核对下载完整性。哈希不是发布者身份签名，应从可信仓库获取安装器。
2. 解压到独立目录，创建另一个空的赛题项目目录，不把解压根当作赛题根。
3. 选择一个平台，先检查再安装：

```text
python "<解压目录>/install.py" --project-root "<赛题目录>" --platform codex --check
python "<解压目录>/install.py" --project-root "<赛题目录>" --platform codex
```

| 平台 | 参数 | 目标目录 |
|---|---|---|
| Codex | codex | .agents/skills/ |
| Claude Code | claude | .claude/skills/ |
| Trae | trae | .trae/skills/ |

必须明确选择平台，不自动猜测，也不会同时安装三份。路径含中文、空格时保留引号。
安装器只安装十个完整 Skill 目录，并写 .mathmodel/install.json 与安装锁；不会覆盖 AGENTS.md、CLAUDE.md、requirements.txt、其他 Skills、problem_files/ 或 paper_output/。

安装后刷新宿主的 Skill 发现或重新打开项目。让 Agent 读取实际安装目录中的 paper-workflow-orchestrator/SKILL.md。平台目录测试不等同于宿主自动发现功能已实测。

### 宿主版本与发现检查

2026-10-19 在 Windows 的独立中文、空格路径项目中实测：

| 宿主 | 本地发现结果 |
|---|---|
| Codex 桌面内置引擎 `0.163.0-alpha.10.2` | `skills/list` 返回十个项目 Skill，均为启用状态 |
| Codex CLI `0.88.0` | `.agents/skills/` 下十个 Skill 均未被发现 |
| Claude Code `2.1.150`，标准启动模式 | 初始化命令列表返回十个项目 Skill |
| Trae `3.5.71` | 安装及脚本测试已通过，GUI 发现暂未验收 |

这不是最低版本列表，也不代表其他未测试版本必然兼容。Codex 桌面自带引擎与终端中的 `codex --version` 可能不同；不要根据“装了 Codex 桌面版”推断旧 CLI 也支持新目录。旧 CLI 应升级后再使用，不要额外复制到 `.codex/skills/` 绕过发现问题，安装器也不会自动修改全局 CLI。

Claude Code 的以上结果不包含 `--bare` 最小启动模式；本机该模式的初始化列表未列出项目 Skill，不能作为正常模式的发现测试替代。
这些验收只读取宿主本地发现结果，没有发送用户任务或调用模型，不证明模型已经正确执行 Skill 正文或生成合格论文。

## 依赖与启动

在赛题使用的 Python 环境中运行，不必将依赖清单复制到项目根：

```text
python -m pip install -r "<解压目录>/requirements.txt"
python -m pip check
```

仅需要优化求解时安装 requirements-modeling.txt。LibreOffice 是正式 Word/PDF 渲染的必要依赖，不由安装器下载。
将题面、官方附件放在赛题目录的 problem_files/，向 Agent 发送：

```text
请读取已安装的 paper-workflow-orchestrator Skill，按 S0-S8 完成这个赛题。
从赛题根运行预检，真实执行计算，保留证据，完整章节写作，检查最终 Word/PDF。
不得把安装成功或 quickstart 草稿称为正式论文通过。
```

Skill 文档中的 <SKILL_ROOT> 指已加载 Skill 文件夹的父目录，替换成实际绝对路径；它不是环境变量。
脚本与资源相对安装位置定位，输入输出相对赛题根定位。不要切入 Skill 目录运行赛题。

## 手动安装

将通用包内 skills/ 下的十个完整目录复制到一个目标目录，不只复制 SKILL.md，也不要将外层 skills/ 再嵌套一层。
保留 scripts/、references/、agents/ 和 Edition marker。agents/openai.yaml 是可选宿主元数据，不影响通用正文。
合法手动安装可以运行，无需伪造安装记录；安装器不会自动接管它。

## 冲突与升级

一个项目只启用一个 edition、一个安装位置。预检扫描 skills/、.agents/skills/、.codex/skills/、.claude/skills/、.trae/skills/，识别旧入口及 Standard/Lite/Flash/Pro。
无记录旧包、缺文件、用户修改、额外自建文件、混装或另一安装位置均阻塞并列出冲突。先自行备份、整理冲突，再重新安装；没有 --force。
源码仓库和下载包是安装源，不是已启用安装；不要将其根目录作为赛题目录，项目子目录中的下载包不会被递归误判为安装。

有安装记录且内容未被修改时，可以显式升级到同一主版本内的新版本。先停止正在运行的建模任务：

```text
python "<新版解压目录>/install.py" --project-root "<赛题目录>" --platform codex --upgrade --check
python "<新版解压目录>/install.py" --project-root "<赛题目录>" --platform codex --upgrade
```

相同包重复安装不写文件。不支持降级、同版本不同内容替换、跨主版本或跨 edition 升级。
升级不会修改、重新签署或批准旧论文证据；之后重新运行预检，并按原有证据新鲜性规则复核后续门禁。

`2.4.0-dev.3` 更新了 S6 检查策略，旧 PASS 必须重新审计。正式图表必须可读取且绑定真实运行；S3 的 `needs_review` 探索草图不能直接升级成实验结果。缺少运行记录时修正赛题代码并重新计算，不能手改哈希。新审题提取若提示 `NEEDS_REVIEW`，由 Agent 对照原件核对分问、公式和单位后记录复核。
`2.4.0-dev.4` 统一了十个 Skill 的 `description`，并新增 `compatibility` 字段：描述改为中文第三人称并写明适用时机，环境要求（Python 3.11-3.12、LibreOffice、可选 scipy）写进元数据。这只影响 Skill 发现与元数据，不改变既有证据、写作门禁和渲染结果；已装旧版的项目需重新安装才能拿到新描述。

### 从 dev.4 升级到 2.4.0-dev.5

1. 保留赛题目录和已有的 `paper_output/code/`。若在安装目录的 `context-memory-keeper` 模板里写过本题笔记，先把个人内容备份到项目的 `paper_output/context/`。安装器遇到本地修改会停止，先核对差异，保留原件。
2. 重新预检，用 `workflow_guard.py --status` 找到第一个失效阶段。按原件复核分问，补充路线中每问所用的文件、工作表和字段。重建导入报告、数据计划和图表计划。已有专用读表脚本时，按数据 Skill 里的 `references/data-integrity.md` 核对报告格式。
3. S6 使用策略版本 3。旧版 PASS 需要重新审计。把新的数据来源和计算入口与既有赛题代码逐项合并，保留手工实现，按需重跑实验。正式交付时重新检查受影响的写作和渲染产物。

### 从 dev.5 升级到 2.4.0-dev.6

用 `--check --upgrade` 预览变更，再用 `--upgrade` 安装。重新预检并核对 `input_manifest.json`，尤其是制表符分隔的 TXT。存在另一份可读题面时，具有清晰表头和稳定数值列的 TXT 可能从题面改判为原始表格。确认字段和用途后重跑受影响的导入与模型步骤。如果之前为同一份 TXT 做过 CSV/TSV 副本，只选用一个来源，避免重复计数。

### 从 dev.6 升级到 2.4.0-dev.7

使用 `--check --upgrade` 预览，再用 `--upgrade` 安装。保留已有文稿和自定义大纲。若用户明确要短报告，先备份 `paper_output/`，从写作计划开始按指定范围重新检查。只更换字体或渲染器时重新执行格式和 PDF 检查，逐页目检。出现汉字提取异常时先确认 LibreOffice 可用字体和导出文本映射，检查 PDF 中的方框、缺字和空白。旧渲染结果不会自动得到新检查的认证。

### 从 dev.7 升级到 2.4.0-dev.8

十个模块的依赖说明移至 `metadata.compatibility`，便于只接受有限顶层字段的宿主读取。手工提取依赖时请更新字段路径。安装依赖仍以需求文件和预检为准。

使用 `--check --upgrade` 预览，再用 `--upgrade` 安装。仅在项目有明确停止点时给预检加 `--scope review`、`analysis`、`short-report` 或 `competition`。独立计算的 `handoff.py run` 只依赖标准库和解题脚本自身依赖。没有项目记录的旧工程可在替换原件前先 `handoff.py record --result paper_output/results/metrics.json`，或指定自己的结果 JSON。

若已换表，先保留旧目录。预检会在更新清单前比较旧指纹。缺少原记录时，当前文稿和结果只能按现场状态登记，需人工确认原版本。详细操作见安装目录 `paper-workflow-orchestrator/references/handoff.md`。不要把历史稿覆盖成新稿。

## 中断恢复

正常异常自动回滚；断电或进程被强制结束后，事务日志会使预检阻塞。用完整通用包中的安装器执行：

```text
python "<解压目录>/install.py" --project-root "<赛题目录>" --recover
```

恢复只回滚已记录且未被修改的安装文件。若暂存备份或目标被用户改动，恢复会停止，不覆盖这些改动。
不要手动编辑 install.json 或 transaction.json 来绕过冲突；安装记录不是论文门禁。
