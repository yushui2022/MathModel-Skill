<div align="center">
  <img src="./assets/mathmodel-banner.png" alt="MathModel Skill：豆包坐镇指挥，Fable 推导模型，Astra 编写代码" width="100%" />

# MathModel Skill Standard

### 从赛题分析、真实计算到可复现的数学建模论文

[![Version](https://img.shields.io/badge/version-2.4.0--dev.8-0f766e)](./VERSION)
[![Platforms](https://img.shields.io/badge/platforms-Codex%20%7C%20Claude%20Code%20%7C%20Trae-111827)](#快速导入使用)
[![License](https://img.shields.io/badge/license-MIT-16a34a)](./LICENSE)

</div>

[有无 Skill 实测](#有无-skill-实测) · [按交付物选提示词](docs/choose-workflow.md) · [安装与第一次使用](#快速导入使用) · [工作流原理](#原理介绍)

> **只想算一问？** 可以先[直接让模型算并复核](docs/choose-workflow.md#直接计算)。需要多人接力、跟踪附件变化或交付 Word 与 PDF 时，再考虑 Standard。下方公开了[同一个模型在三种条件下的结果](#有无-skill-实测)。

**Standard 2.4.0-dev.8** 把一次计算、队内交接和完整论文放在同一个入口。告诉 Agent 你希望收到什么即可。开发版维护在默认分支 `standard`，可[下载通用包](dist/MathModel-Skill-Standard.zip)或查看[安装与升级说明](docs/agent-install-guide.md)。

| 这次要什么 | 给 `paper-workflow-orchestrator` 的一句话 | 首先看哪里 |
|---|---|---|
| 只算一问 | 只算第 2 问，给我结果、单位、能从原件复跑的脚本和独立校验。 | 本题结果与 `handoff/HANDOFF.md` |
| 只审题 | 请按 `review` 逐问核对表、列、单位和疑点。 | S1 来源表 |
| 分析交接 | 按 `analysis` 完成建模、实际计算和证据核对，先不写论文。 | S6 和交接索引 |
| 换附件 | 找出改了哪些附件，比较新旧结论。保留手工稿，另交更新建议。 | `handoff/REVIEW.md` 及候选目录 |
| 短报告或竞赛论文 | 明确受众、页数和比赛要求，交可编辑 Word 和逐页检查过的 PDF。 | S8，分别按 `short-report` 或 `competition` 验收 |

路径相对 `paper_output/`。有交接记录时，`handoff.py check` 可在重算前提示哪些文件需重看。`run` 只运行明确指定、已审阅的独立 Python 脚本。工具在临时目录计算并另存候选，不能代替公式、单位和语义核查。详见[换数操作与恢复](skills/paper-workflow-orchestrator/references/handoff.md)。

### 附件处理对照测试

在同一批 24 个公开场景中，**dev.4 通过 7 项，dev.5 通过 24 项**。覆盖导入全流程、异常拦截、逐问选表和中断恢复。旧版在两道预测任务里算对了数值，却给第二问的图选错了表。新版让图表计划和建模代码使用同一份来源声明。

这组用例专门检查已知风险。另用两个独立会话试做同一道单车题，两版最终答案都正确。新版使用内置脚本生成了逐问计划。结果不衡量论文质量或获奖概率。

[查看评分规则与复现命令](benchmarks/attachments/README.md) · [逐项原始结果](benchmarks/attachments/results/dev4-vs-dev5.json) · [查看 CI 运行记录](https://github.com/yushui2022/MathModel-Skill/actions/workflows/ci.yml)

**版本分工：低负担 → 速度优先 → 标准交付 → 旗舰验证**

Lite、Flash、Standard、Pro 的定位不同，分别在独立 Git 分支维护，不是安装后的切换模式。Flash 是速度优先路线，不表示它在质量档位上高于 Lite：

| 档位与版本 | 推荐模型示例 | 流程与交付能力 |
|---|---|---|
| **速度优先** [**Flash（预发布）**](https://github.com/yushui2022/MathModel-Skill/tree/flash) | **DeepSeek/Gemini/GLM 等 Flash 类模型**；优先快速出稿 | **基础长文草稿**：真实实验、图表、结果和约 18–22 页目标的 Word；不含严格终稿门禁。 |
| **1 · 入门档** [**Lite**](https://github.com/yushui2022/MathModel-Skill/tree/lite) | **DeepSeek 等模型**；优先低负担运行 | **基础建模报告**：一个入口、六步流程，真实计算与基础 Word 导出；不含严格引文、原生 Word 公式和 PDF 验收。 |
| **2 · 标准档** [**Standard（默认）**](https://github.com/yushui2022/MathModel-Skill/tree/standard) | **[GPT-6.1 Sol](https://developers.openai.com/api/docs/models/gpt-6.1-sol) / [Claude Opus 5.5](https://platform.claude.com/docs/en/models/opus-5-5/overview)** 等；兼顾能力与投入，旧款强模型仍可用 | **正式竞赛论文**：完整章节写作、证据与写作检查、原生公式 Word 和 PDF 渲染检查，流程复杂度可控。 |
| **3 · 旗舰档** [**Pro（预发布）**](https://github.com/yushui2022/MathModel-Skill/tree/pro) | **[GPT-6 Astra](https://developers.openai.com/api/docs/models/gpt-6-astra) / [Claude Fable 5.1](https://platform.claude.com/docs/en/models/fable-5-1/overview)**，以及 **Opus 5.5 / GPT-6.1 Sol**；接受高计算投入 | **高强度研究与验证**：多路线比较、独立复算、稳健性实验、五角色审稿和 Word/PDF 检查；有三个用户确认点。 |

模型推荐更新于 **2026-10-07**：已核对 Opus 5.5、Fable 5.1、GPT-6.1 Sol 的官方配置资料，尚未完成这些模型的完整赛题长文实测。**档位区分的是工作流，不是模型使用权限**：同一个模型可选 Standard 控制投入，也可选 Pro 加深验证；GPT-5.5、GPT-5.6 Sol 等旧款强模型仍可使用 Standard。

这不是对同品牌所有模型的固定排名，也不是质量认证。模型名称、API 档位与宿主实际能力须分开核对；中转站的显示名不能证明底层型号。

另有 [**LaTeX（实验性预发布）**](https://github.com/yushui2022/MathModel-Skill/tree/Latex)：旧版工作流的 TeX/PDF 导出分支，**不是另一个能力档位**，也不是当前 Standard 或 Pro 的 LaTeX 模式。

**一个项目只安装一个版本、一个安装位置，不要混装。** Flash 只追求快速基础稿；需要正式交付请选 Standard，需要最高验证深度请选 Pro。各版本的具体导入方法见下方快速使用说明。

## TokensFactory

<p align="center">
  <a href="https://tokensfactory.cc/">
    <img src="./assets/tokensfactory-logo.png" alt="TokensFactory Logo" width="96" />
  </a>
</p>

### TokensFactory

这是我的大学朋友 **Yeadon** 开的中转站，也非常感谢他当年带我走向 AI 的道路。[TokensFactory](https://tokensfactory.cc/) 支持 OpenAI、Claude、Gemini 等兼容接口，主打一个**量大管饱**，适合需要快速调用图片、视频或文本模型的个人开发者和团队。需要接入 Agent 时，可以查看 [TokensFactory Agent 快速接入](https://tokensfactory.cc/skills)。


## 有无 Skill 实测

**写清交付要求后，三组各交了 10 份分析脚本，都能独立重跑，换数据后仍然达标。** 两个安装组在 10 道分析题上均比无 Skill 耗时更长，也更常保留附件指纹，便于队友核对数据版本。这批结果没有显示稳定的解题准确率优势，论文质量还需单独评阅。

2026 年 12 月 15 日，项目自测使用同一 Codex 默认配置（主会话 `gpt-6.3-astra`，`persistent`）。6 类任务各 2 套合成数据，每套给三个全新会话各做一次，共 **36 次**。三组分别为无 Skill、开测时默认分支 [dev.4](https://github.com/yushui2022/MathModel-Skill/tree/458eb99e293b1c4437ed5e894c691e251151fb3c) 和 [dev.5](https://github.com/yushui2022/MathModel-Skill/tree/f70c56e82c9fdb0c73c24e11719c5c17bedfdbc1)。同题的题面与附件逐字节相同，都能用 Python 和 LibreOffice。两个安装组明确要求调用入口。按实际交付文件核验，内部检查成绩不计分。

<!-- skill-ab:start -->
| 同一批输入 | 无 Skill | Standard dev.4 | Standard dev.5 |
|---|---:|---:|---:|
| 封闭题全部字段正确 | 8/8 | 8/8 | 8/8 |
| 未来订单 WAPE（两套，越低越好） | 4.260% / 5.101% | 4.093% / 5.101% | 4.148% / 5.233% |
| 仅交付脚本和原始附件重跑达标 | 10/10 | 10/10 | 10/10 |
| 换成未见过的同结构数据后达标 | 10/10 | 10/10 | 10/10 |
| Word 与 PDF 的指定客观项全部通过 | 2/2 | 2/2 | 2/2 |
| 附加观察 · 可查到每份附件的 SHA-256 | 0/12 | 12/12 | 11/12 |
| 10 次分析的耗时中位数 | 61.9 秒 | 172.7 秒 | 166.4 秒 |
| 2 次短报告的耗时中位数 | 203.5 秒 | 380.2 秒 | 388.9 秒 |

**另测项目续做。** 预检完成后再改一个数字、删除原表或补交新表，分别单独运行输入检查。下表只测[固定安装包的行为](benchmarks/skill_ab/GUARD.md)，没有调用模型。

| 12 套材料 | dev.4 | dev.5 |
|---|---:|---:|
| 原件未变时正常通过 | 12/12 | 12/12 |
| 同名同大小改值后报警 | 12/12 | 12/12 |
| 删除附件后报警 | 12/12 | 12/12 |
| 新增附件后报警 | 0/12 | 12/12 |
<!-- skill-ab:end -->

封闭题包括多表对账、滚动回测、停仓调度和摘要纠错。两套开放预测各有 42 条隐藏真值。WAPE 是绝对误差之和除以实际订单总量，沿用上周同日分别为 12.437% 和 13.600%。短报告核对四个比例、Word 表格、图形、原生公式和 PDF 页数。耗时含工具执行与等待，不含安装，未测 token 或费用。哈希帮助核对版本，无法证明读对了表。每题每组各一次，结果不外推到其他模型、真实比赛或自动触发。

**另有三项复核，均不并入主实验。**

- [换数时简报会更新吗？](benchmarks/skill_ab/README.md#换数时简报会更新吗) 保留原简报再跑 30 份解题程序，只有 1 份同时更新文字。配送题最低费用从 642 变成 777 元，三组原简报都仍写着 642 元。题面只要求脚本更新数值，此项未扣分。
- [同一批脚本能稳定领先吗？](benchmarks/skill_ab/FORECAST.md) 把 6 份预测代码分别跑在相同的 100 套新合成数据上。原题 1 的无 Skill、dev.4、dev.5 三份脚本，平均 WAPE 为 4.5175%、4.6455%、4.5428%，领先者从 dev.4 变成无 Skill。原题 2 分别为 4.3741%、4.3770%、4.3771%。重复运行程序没有增加模型样本量。
- [完整论文有什么区别？](benchmarks/skill_ab/contest/README.md) 同一道模拟校赛题另开 3 个会话，三组调度表都达到最优，按无 Skill、dev.4、dev.5 的顺序分别交出 9、24、18 页 PDF。无 Skill 给出了同价替代方案，两个安装组还统计了全部并列最优表。可以[隐藏组名对照读稿](benchmarks/skill_ab/README.md#隐藏组名看原稿)，自行判断哪些内容值得多花时间。

**复核入口**　[逐题结果与原件](benchmarks/skill_ab/RESULTS.md) · [实际提示语](benchmarks/skill_ab/PROMPTS.md) · [实验方案](benchmarks/skill_ab/PROTOCOL.md) · [复算方法](benchmarks/skill_ab/README.md) · [舍入勘误](benchmarks/skill_ab/ERRATA.md) · [按交付物复制提示词](docs/choose-workflow.md)

评测在 `benchmarks/skill_ab/` 独立运行。题目、答案和评分器都不会进入 Skill 或安装包。

## 快速导入使用

### 1. 下载一个通用包

下载本开发分支的 [MathModel-Skill-Standard.zip](./dist/MathModel-Skill-Standard.zip)，可用 [SHA256SUMS.txt](./dist/SHA256SUMS.txt) 核对完整性。另有一个等价的 [MathModel-Skill-Standard-store.zip](./dist/MathModel-Skill-Standard-store.zip) 供技能市场上架：内容相同，根目录多一份 `SKILL.md` 条目说明，两个包都用同一个 `install.py` 安装。**2.4.0-dev.8 尚未发布正式 Release**；历史 Release 保持原有平台包，不代表本开发版。

本版收紧正式证据检查：失败或未知状态不放行，探索草图不冒充模型实验，图表必须可读取且绑定实际运行。题面分问、公式或图片提取不完整时，需 Agent 对照原件复核。升级后旧 S6 PASS 不再沿用，请重新预检、补齐运行证据并执行审计；不会自动改写旧赛题产物。

Codex、Claude Code、Trae 使用完全相同的 Skill 内容，只需选择不同安装位置。不要把 Standard、Lite、Flash、Pro 或 LaTeX 混装。

### 2. 安装到独立赛题项目

将通用包解压到一个独立目录，准备好另一个赛题项目目录。使用 Python **3.11 或 3.12**：

```text
python "<解压目录>/install.py" --project-root "<赛题目录>" --platform codex --check
python "<解压目录>/install.py" --project-root "<赛题目录>" --platform codex
```

| Agent | `--platform` 参数 | 项目内安装位置 |
|---|---|---|
| Codex | `codex` | `.agents/skills/` |
| Claude Code | `claude` | `.claude/skills/` |
| Trae | `trae` | `.trae/skills/` |

安装器仅复制 Skills 并记录文件哈希，不联网，不覆盖项目根配置、依赖文件、赛题或旧结果。旧安装会列出冲突，需要先自行备份、整理；没有强制覆盖选项。安装完成后刷新 Agent 的 Skill 发现，或重新打开项目。

**宿主兼容性：** 本机 Codex 桌面内置引擎与 Claude Code 已通过全部十个 Skill 的本地发现验收，Trae 的 GUI 发现暂未验收。旧 Codex CLI `0.88.0` 实测不会发现 `.agents/skills/`，需使用支持此目录的宿主；不要再复制一份到 `.codex/skills/` 造成混装。版本、测试方式与边界见 [宿主发现验收](docs/host-discovery-validation.md)。

**不使用安装器也可以：** 将包内 `skills/` 下的十个完整目录复制到上表中的一个位置，不能只复制 `SKILL.md`。手动安装不自动纳入托管升级。

在你为赛题准备的 Python 环境中单独安装依赖：

```text
python -m pip install -r "<解压目录>/requirements.txt"
python -m pip check
```

优化求解需要时再安装包内 `requirements-modeling.txt`。正式交付还需要 **LibreOffice**；没有它可以进行前期工作，但不能通过最终 PDF 渲染检查。升级、中断恢复和手动安装说明见 [安装指南](docs/agent-install-guide.md)。

### 3. 放入赛题与附件

在项目根目录创建 `problem_files/`，放入赛题、官方附件与数据。例如 Codex 项目：

```text
your-project/
├── .agents/skills/
├── .mathmodel/install.json  # 安装器管理记录，手动安装没有此文件
└── problem_files/
    ├── 赛题.pdf
    └── 附件.xlsx
```

Claude Code 或 Trae 使用上表中自己的 Skill 目录，输入目录保持不变。

### 4. 对 Agent 说

只需要核数或途中交接时，选用[对应场景的短提示](docs/choose-workflow.md)。需要完整竞赛论文时可以这样说。

```text
请使用 paper-workflow-orchestrator 完成这个数学建模项目。
赛题和官方附件已放在 problem_files/。
先按 competition 预检输入，再执行 S0–S8，真实运行代码并保留结果证据。
采用完整章节写作，允许分多轮完成，最后统一全文，不要只输出摘要或拼接微单元。
请核对当年赛题的篇幅和格式规则，不自行降低为短报告。
所有赛题产物写入 paper_output/；证据、写作与 Word/PDF 检查未通过，不要称为最终稿。
```

如果附件有多张表，建议先让 Agent 核对一小步，确认后再继续正式建模。

```text
请用 paper-workflow-orchestrator 先做到 S3。逐问列出原始文件、工作表、字段和单位，
排除提交模板与测试记录，抽取一个能从原件直接计算的小计复算，保留核对代码。
先不跑正式模型，也不写论文。
```

正常使用不需要手工执行整套脚本。若 Agent 没有识别入口，让它先读取所安装目录中的 `paper-workflow-orchestrator/SKILL.md`。继续上次任务、修复章节的提示词见 [启动与恢复提示词](docs/starter-prompts.md)。

完整论文交付后，先看下列文件。

| 产物 | 位置 |
|---|---|
| 正式 Word | `paper_output/final_paper.docx` |
| 正式 Markdown 源稿 | `paper_output/final_paper_source.md` |
| 渲染 PDF | `paper_output/qa/rendered/final_paper.pdf` |
| 代码、结果与图表 | `paper_output/code/`、`results/`、`figures/`、`tables/` |
| 最终检查报告 | `paper_output/format_check_report.json` |

## 原理介绍

### 先计算、后成文

Standard 保留 S0-S8 单一工作流。不同 Skills 各自负责一个环节，用实际文件和证据交接，而不是仅依赖对话记忆。

```text
S0 输入与安装预检 → S1 题意分析 → S2 模型路线
→ S3 数据与图表计划 → S4 编写代码 → S5 真实运行
→ S6 证据检查 → S7 自适应正式写作 → S8 Word/PDF 检查
```

脚本、输入和输出都记录 SHA-256。证据或已审计文件变化后，依赖它们的通过状态会失效，必须重新计算或验证。安装目录只保存通用能力，当前赛题代码始终写到 `paper_output/code/`。

### 附件读取与清洗可靠性

预检、审题和导入共用一份附件清单，提交模板不参与建模。CSV/TSV 保留文本编号、空白、零值和重复行。Excel 按工作表独立导出，遇到错误单元格、未核验公式或合并表头时提示专门处理。报告记录原件、导出路径、行数和 SHA-256。

多表题在 `model_route.json` 按问说明 `data_source`、`sheet`、`required_fields` 和辅助表 `additional_sources`。选择不明确时保留 `needs_binding`，补全路线再生成计划。原件未变时重复预检可以续跑。更换附件或重新导入后，旧计划需要更新。升级旧项目请先看[升级说明](docs/agent-install-guide.md)，S6 策略版本 3 要求重新审计旧证据。

字段单位、编号含义和预测任务的训练/验证切分仍由赛题代码明确，导入 PASS 不代表数据语义或模型正确。详见 [数据处理规则](skills/data-cleaning-and-visualization/references/data-integrity.md)。

### 可复用建模代码

2.4 开发版将当前数据绑定延伸到建模代码与运行记录，不再递归扫描旧清洗批次。新增明确字段/样本划分的回归基线：只在训练集拟合预处理，输出留出集误差、均值基线和残差。另提供线性优化解的约束、边界、整数性和目标值复核；不声称自动证明最优性。

基础工具复用现有 NumPy/Pandas，不增加必装依赖，不替代赛题分析。用法见 [建模工具接口](skills/model-code-and-result-generator/references/modeling-tools.md)。已有人工修改的赛题代码不会被覆盖，升级旧项目时需要迁移新的输入绑定与运行检查。

新 runner 为每问绑定本次执行 ID，防止零退出却沿用上次结果；结束时记录四份结果契约哈希，手改指标或结论会使 S6 失败。默认每问 600 秒超时，可显式调整；同一项目禁止并发运行，完整日志落盘。旧账本兼容但会提示保障不足，迁移方式与边界见 [运行记录](skills/model-code-and-result-generator/references/execution-records.md)。这些不是安全沙箱或数学正确性证明。

新增[实验验证工具](skills/model-code-and-result-generator/references/experiment-validation.md)：显式时间留出、滚动回测、分组留出，检查声明的特征可用时点，保存逐样本预测和相同划分上的基线。指标自动连接单位、样本范围及来源 CSV。

线性/整数优化可选安装 `requirements-modeling.txt`，使用 SciPy/HiGHS 求解并独立复核约束和目标。记录状态、界、差距与容差，区分可行和数值最优；不以退出码或一个布尔值冒充最优性证明。S7 策略版本更新，旧写作计划及旧最优性报告需重新生成。工具输出仍需题意审查，不自动放行正式写作。

### 章节写作与局部修复

`paper-formal-writer` 是唯一正式主笔：先制定写作计划，再按完整章节写作与审计；全部章节通过后确定性合并，由 Agent 全文统一改写，最后生成 DOCX。

默认完整竞赛稿使用 `section` 模式。明确要求的短报告可使用 `global`，同类问题连续两次失败后转为章节写作。单章同类问题连续两次失败才启用局部 `micro-repair`；第三次仍失败则阻塞并报告原因，不自动切换版本。旧微单元与 quickstart 只保留为非正式草稿。

### 篇幅、证据与渲染检查

2.4 开发版增加[数值结论绑定](skills/paper-formal-writer/references/metric-claims.md)：关键指标连接单位、样本范围、训练/测试划分、实验记录和来源表格。章节稿及最终稿通过旁路 JSON 记录逐句核对，拦截口径混淆、未经声明的百分比换算和无验证依据的最优性表述；记录不进入 Word 正文。旧正式写作计划需要重新准备，缺失元数据须回到计算环节补齐。这是可追踪性和一致性检查，不代替数学正确性审阅。

默认完整稿规划至少 14000 有效字符，检查主稿至少 8000 有效字符、附录前渲染页数至少 18 页。**这些是防止极短稿的项目默认值，不是所有比赛的统一规定，也不是优秀论文标准。** 具体比赛的页数上限和计页方式仍要单独核对。

每问需要实质性的建模、计算结果与解释；注释、代码块和附录不能用于填补主稿长度。范围调整或短报告必须明确说明理由，不用空页、放大排版或重复正文凑数。

正式稿要求新鲜的证据与写作检查、可编辑的 Word OMML 公式和真实 LibreOffice 渲染。完整稿和短报告不能通过 `--render skip` 完成最终检查；仅明确的安装测试允许豁免，并标记为 `SMOKE_TEST_ONLY`。

明确要求短报告时，说明用途、页数和交付格式。比如「给评审会写 2–4 页简报，交 Word 和 PDF，保留模型依据和数据来源」。`short-report` 不套用竞赛稿的章节编号或文献数量，仍需复核证据、图表、公式和实际渲染。通过后只标记 `SHORT_REPORT_ONLY`。请另行核对页数上限，逐页检查中文缺字、公式和图表裁切。

## 验证状态与详细文档

- 新增[两个原创离线验收案例](benchmarks/validation/README.md)，覆盖真实 runner、S6 和 S7 数值声明连接，并用解析关系/穷举核算结果。这些是软件验收案例，不是竞赛论文质量评测。
- [持续集成](https://github.com/yushui2022/MathModel-Skill/actions/workflows/ci.yml) 检查 Windows、Ubuntu 和 macOS 的安装与核心流程、确定性打包、真实 LibreOffice 渲染及[附件基准](benchmarks/attachments/README.md)。历史范围见[迁移验收记录](docs/universal-package-validation.md)与[宿主发现验收](docs/host-discovery-validation.md)。
- 历史 B 题工程示例没有重新生成，可用于理解产物组织方式，不代表通过当前全部检查。真实赛题约 20 页终稿的质量验收仍未完成。
- 文档索引：[安装指南](docs/agent-install-guide.md) · [正式写作指南](docs/formal-paper-authoring.md) · [工作流契约](docs/workflow-contracts.md) · [输出目录](docs/output-layout.md) · [Agent 原生工作流](docs/agent-native-workflow.md) · [启动与恢复提示词](docs/starter-prompts.md) · [提示词资产](docs/prompt-assets.md) · [CUMCM 论文规范](docs/cumcm-paper-standard.md) · [技能市场上架说明](docs/marketplace-listing.md)
- 验收与示例记录：[通用包迁移验收](docs/universal-package-validation.md) · [宿主发现验收](docs/host-discovery-validation.md) · [2.4 实验验证工具升级](docs/standard-2.4-validation-plan.md) · [2.4 证据门禁修复验收](docs/standard-evidence-hardening-validation.md) · [2.4 Skill 元数据验收](docs/standard-skill-metadata-validation.md) · [示例工作流说明](docs/generated-demo-workflow.md) · [Quickstart 演练](docs/demo-walkthrough.md) · [Skill 评估集](evals/README.md)
- 分支 `dist/` 是随提交维护的构建包；历史 Release 是固定版本快照，不会随 README 更新而被覆盖。本次通用包迁移不创建正式 Release。

开发者可在完整克隆的仓库中运行以下检查。

```bash
python -m pip install -r requirements.txt -r requirements-modeling.txt
python scripts/check_skills.py
python scripts/check_skill_triggers.py --strict
python -S tests/test_installation.py
python -u tests/run_tests.py
python tests/test_paper_scope.py
python tests/test_data_integrity.py
python tests/test_attachment_handoff.py
python tests/test_evidence_integrity.py
python tests/test_modeling_tools.py
python tests/test_runner_integrity.py
python tests/test_validation_tools.py
python tests/test_validation_integration.py
python tests/test_installed_workflow.py
python tests/test_claim_bindings.py
python scripts/build_release_packages.py --verify
python benchmarks/attachments/run.py --compare --json comparison.json
python benchmarks/attachments/report.py comparison.json --verify-checkout --html comparison.html
python benchmarks/attachments/replay_field.py
```

[MIT License](LICENSE)，Copyright (c) 2026 yushui2022.
