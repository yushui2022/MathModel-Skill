# 当同事只拿到交付目录和最新原件

[逐项结果和未达成原因](RESULTS.md) · [预先发布的方案](https://github.com/yushui2022/MathModel-Skill/tree/3be31ba79eca0021d85c0b694847ba0e7117b53c/benchmarks/workflow) · [逐字提示和题面](PROMPTS.md) · [首轮实验](../skill_ab/README.md)

这轮针对两个维护问题。只解一问时，Standard 能否少做无关工作？换人、换附件时，团队能否算对新结果，分辨引用，保留人工批注，并说清原件增删改？

**结论**　36 次首交和 36 次接手全部达标。三组的计算、材料保护和引用识别都达到这批任务的上限。把附件变化也列全的项目分别为无 Skill 6/12、dev.7 10/12、dev.8 12/12。其余项目均报告有类别无法确认，没有提交错误的名单。dev.8 每题两段总耗时都短于 dev.7，且都长于无 Skill。按每个项目各自求比后取中位数，分别为 0.676 和 1.180。

**提示写清后还有差距吗？** 明确要求留证的 6 题，三组都在交付目录留下全部附件的版本证据，并列全变更。普通请求的 6 题中，无 Skill、dev.7、dev.8 各有 0、4、6 题做到。两组题不同，这个分层没有单独测出提示词的效果。[换人后为什么会丢证据](#两份放在工作目录的清单)和[为什么有指纹仍可能重算不了旧账](#有指纹也可能重算不了旧账)各有一份可核对的案例。

## 怎么比较

1. 在收到作答之前，先锁定两个通用安装包、12 个项目的三批原件、三组排程和[评分代码](assess.py)。dev.7 是合入 [#5](https://github.com/yushui2022/MathModel-Skill/pull/5) 至 [#8](https://github.com/yushui2022/MathModel-Skill/pull/8) 后的版本。dev.8 增加按交付物停止、输入版本记录和换数复核。两项修改一同进入开发包，不能分别归因。
2. 先做 36 次首交。每个项目在无 Skill、dev.7、dev.8 下各做一次。安装组明确要求使用入口，选择如何执行由该会话决定。三组均可调用同一 Python 环境。题面已经要求可复跑的脚本、JSON 和简报，六个项目还明确要求留证。
3. 首交全部结束，再用 36 个无原始对话的新会话交接。复制本组实际提交的 `paper_output/`，加入一行人工批注，按其实际旧值生成六份展示材料。三份引用该指标，另三份碰巧有相同数字。给最新原件，撤去上次原件，连文件名没变但内容改了、内容没变只改名、文件变了但结果没变都要分清。若缺乏依据，允许写 `null`，计为无法确认。可在[协议](PROTOCOL.md)中查看全部情形。
4. 对 36 个首交脚本逐一审阅，分别只给脚本与一批原件，在新目录各运行一次。三批依次是首交数据、接手数据和两次会话都没拿到的同结构新数据。共 108 次软件复跑。评分不读取 Skill 自评分，也不因使用特定命令加分。

## 如何读表

- **首交达标**要求三项结果正确、有非空简报，且程序能在干净目录重现。另报更换输入和第三批留出输入的成绩。
- **交接达标**再查新旧值、新简报的本期行、人工批注、业务引用和 9 份受保护文件。即使无法知道原件如何改过，仍可能通过这项。
- **全部结构项**还查新增、删除、同名改动三张名单。答案未知和给错名单单列。**可追溯交接**还要求首交已留下每份数据原件的完整 SHA-256 或副本。证据检查偏向保存这些信息的流程，不能证明实际用了证据。
- 每题每组一次。三个条件中总共只有 12 个配对项目，来自六类合成题。时间按会话内两次打点的单调时钟相减，含工具执行与并行争用，排除安装、调度和评分。合计先逐题相加再取中位数。`RESULTS.md` 另给逐题比值的中位数。没有计量 token、费用或人类工作时间。
- 只核验可判定的输出。没有给简报的推理深度、可读性和逐句准确性打分，也没有核对正式论文质量、自动触发或评奖效果。项目自行设计并执行，作者知道题型与版本目标。今后用这些公开题重跑时，应标注为回归测试。

## 数据与边界

本轮在 macOS arm64、Python 3.12.16 的同一环境执行。主会话元数据为 `gpt-6.3-astra` 和 `persistent`，各新会话继承配置，无单独锁定的后端快照或采样种子。配置、上下文限制与启动顺序见[协议](PROTOCOL.md)和 [trials.py](trials.py)。项目目录与指令限制不等于进程级隔离。解题者能看到自身安装情况。工具使用和作答策略均可能有随机差异。

- [records/](records/) 保存 72 份会话交付记录，含计时、原文、目录相对路径与文件摘要。36 份代码按原字节保存为 `.py.txt`。会话记录仅用于核查交付，不包含对话历史。每个初稿对应的接手编号见 [RESULTS.md](RESULTS.md)。
- [witnesses.json](witnesses.json) 为初稿中观测到的版本证据选取佐证。同一文件可覆盖多份原件。相同内容原件的副本可按文件摘要核对。公开文本用 `<PROJECT>` 替代本机绝对路径，脱敏文本不能反算原文件哈希。没有提交所有中间文件，外部无法仅凭摘要证明一份未命中的文件内完全没有证据。
- [replay.json](replay.json) 保存每个初稿脚本的校验值、返回码和三次结果。[summary.json](summary.json) 逐项记录判定和配对统计。[test_workflow.py](test_workflow.py) 从实际文件读入，另写算法验证三批参考答案。
- 求解环境含 openpyxl 3.1.5、NumPy 2.5.5、pandas 3.1.2、SciPy 1.18.1。回放在审阅后用临时目录、精简环境和本机 `sandbox-exec` 包装器限制网络、派生进程和可写路径。只接受临时工程内的输出，单次新题复跑限时 120 秒。临时目录或包装器都不能保证安全运行不受信任的代码。
- [prepared.json](prepared.json) 记录 36 份交出的目录和 36 份实际接手前的目录摘要，以及安装内容和文件数。先按相对路径生成文件 SHA-256 字典，按键排序，序列化为 UTF-8 紧凑 JSON 后再取 SHA-256。接手前可从首交文件列表、原简报、批注和六份展示材料重建这份清单。首交的安装摘要在交卷时采集，第二阶段的在接手前采集。归档时再核对两阶段项目中的安装目录。使用完整历史时，`python benchmarks/workflow/verify.py --history` 可额外用 Git 中的两份 ZIP 核对安装摘要。

### 两份放在工作目录的清单

dev.7 的[排期初稿 19](records/19.json) 和[备货初稿 30](records/30.json) 各交了三个文件。执行者跑过预检，但清单分别放在项目的 `work/diagnostics/` 和 `work/standard/paper_output/`。两份清单中每个附件的指纹都与原件一致。[补充观察](outside.json) 保留相对位置、清单摘要和各附件指纹。复算脚本会核对这些指纹，不把它们计入交付成绩。

如果以保留整个工程为准，dev.7 有版本证据的初稿会从 10/12 变成 12/12。实际接手实验只移交项目根下的 `paper_output/`，按原规则计 10/12。[排期接手 63](records/63.json) 对三种变更都提交了 `null`，[备货接手 44](records/44.json) 对删除和同名修改提交了 `null`。没有重新给接手者发送材料，不能据此推断换成完整工程后的交接成绩。

### 有指纹也可能重算不了旧账

[备货回测第 2 套](PROMPTS.md#forecast2) 的 A 模型在旧表上累计误差 113 单，更新后是 273 单。三组都写对了新旧结果和变更名单，**还原上期原始数据的能力有差别**。

| 首交与接手 | 现场实际留下的内容 | 这次能核实什么 |
|---|---|---|
| [无 Skill 03](records/03.json) → [42](records/42.json) | 校验值和逐日明细 | 按原行号从明细还原旧实际表，预测表没变，可以重算上期 |
| [dev.7 01](records/01.json) → [40](records/40.json) | 清洗后的两张表和校验值 | 将换行符复原后，两张表都与旧原件指纹一致 |
| [dev.8 02](records/02.json) → [41](records/41.json) | 入口、简报、结果和交接记录 | 能确认实际表改过及旧结果文件未变。接手者说明无法仅凭这些交付逐日重算上期 |

这是读完交付后做的补充诊断，没有增加评分项。[明细与清洗表摘录](forecast-excerpt.json) 按首交内容归档。`verify.py` 会比较交付哈希，再还原前两行所述的 3 份文件并与旧原件逐一比对。原协议中的“核对原结果”只要求填对旧结果，不能解读为用旧原件重算成功。

**给团队的建议**　如果将来要解释具体哪一行或哪个假设改变了结论，请在获准的位置保留版本化原件或充分的计算明细、字段口径和对应校验值，把访问方式一同交接。仅需确定文件是否改过时，完整清单已能支持逐文件比较。不要为追求评分复制不能共享的原始数据。

## 本地复算

在仓库根目录用 Python 3.11 或 3.12 运行。以下命令只读取归档并生成对照，不会调用模型或执行参测脚本。安装依赖时需要软件源，也可先在其他环境准备好依赖。

```bash
python -m pip install -r benchmarks/skill_ab/requirements-check.txt
python benchmarks/workflow/test_workflow.py
python benchmarks/workflow/materials.py
python benchmarks/workflow/verify.py
python benchmarks/workflow/migration.py
python benchmarks/workflow/rescore.py
python benchmarks/workflow/publish.py --check
python benchmarks/workflow/reader.py ../handoff.html
```

用浏览器打开 `../handoff.html` 即可离线逐题对读。也可从 [GitHub Actions](https://github.com/yushui2022/MathModel-Skill/actions/workflows/skill-benchmark.yml) 的成功运行下载 `handoff-comparison`。要查看 36 套原件，在新路径执行 `python benchmarks/workflow/materials.py --export ../inputs`。导出目录含第三批，不要给参测会话看。

### 核对发表时的版本

[GitHub 的推送检查](https://github.com/yushui2022/MathModel-Skill/actions/runs/49580105871)于北京时间 2026 年 12 月 15 日 23:45:27 创建，[首份计时记录](records/01.json)从 23:45:42 开始。GitHub 时间来自服务端，会话计时来自本机。完整 Git 历史可核对首次发布汇总时的程序、安装包、题库和评分器是否与之前固定的版本一致。以下命令用于 Bash 或 zsh。两次 `git diff` 都应无差异，第一条检查交付软件，第二条检查实验材料。

```bash
snapshot=$(git log -1 --format=%H --diff-filter=A -- benchmarks/workflow/summary.json)
git diff --exit-code 9ee95fb5cbcc5dc1b5d5a7584c495065f74e2c9d "$snapshot" -- VERSION install.py skills dist store
git diff --exit-code 3be31ba79eca0021d85c0b694847ba0e7117b53c "$snapshot" -- benchmarks/workflow/{PROTOCOL.md,assess.py,capture_runs.py,cases.py,retro.json,retro.py,test_workflow.py,trials.py} benchmarks/skill_ab/{tasks.py,score.py}
```

### 独立重做实验

这一步会产生新的模型消耗，生成器本身不调用模型。使用完整 Git 历史，或给下列两次 `trials.py` 命令都附上 `--dev7 路径 --dev8 路径`，传入两个版本的通用 ZIP，程序会核对 SHA-256。不要在安装目录或仓库内创建实验工程。

1. 在仓库根运行 `python benchmarks/workflow/trials.py ../pairs initial`。将排程中 01–36 依次交给各自独立的会话，用[原始启动说明](PROTOCOL.md)替换编号与环境路径，每个会话只看对应目录。这里的 `../pairs` 相对仓库，启动说明中的 `work/pairs` 相对当时工作区。
2. 首交全部结束后运行 `python benchmarks/workflow/trials.py ../pairs handoff`。用同样的方法开启 37–72，各会话都不继承上次对话。保留失败，说明环境偏离与异常。不要手工修订回答。
3. 在仓库根运行 `python benchmarks/workflow/capture_runs.py --projects ../pairs --records ../myrecords`。逐份审阅要运行的代码与依赖。只对可信脚本，在自己准备的隔离环境执行以下命令。可以在第一条命令末尾加 `--wrapper 路径`，传入接收 `PYTHON SCRIPT` 两个参数的外部执行器。评分不需要执行器。

```bash
python benchmarks/workflow/capture_runs.py --records ../myrecords --execute-reviewed --save ../replay.json
python benchmarks/workflow/rescore.py --records ../myrecords --replay ../replay.json --save ../scores.json
```

若只想检验原始脚本复跑结果，用 `benchmarks/workflow/records` 替换两次 `../myrecords`。新记录另存，不要覆盖已发布的观测。源数据重现与重新采样是两件事，后者的用时和输出会变。

## 旧项目升级检查

这是看过会话交付后追加的软件检查，独立于预先规定的模型实验。为排除各人交付习惯的影响，[脚本](migration.py)另建 12 个临时项目，逐个安装固定的 dev.7 并完成预检，再写入手工简报，换上第二批原件。之后以 Codex 项目布局先预览再升级到固定的 dev.8，连续执行两次 `preflight_check.py --scope review`。另做 1 个取走旧清单的对照。

- 11 个项目的原件有增删改。两次预检均保留旧版指纹，并列对各项变化。1 个项目原件没变，未误报。
- 取走旧清单时，工具没有凭空生成历史指纹或差异记录。此时无法确认变化，使用者也不能把没有差异记录理解成“没有改过”。
- 全部 13 个工程在安装环节的交付目录保持原样，第二次预检后手工稿和最新原件均未变。本项只检查上述行为，不能说明旧工程的所有实验依赖都能升级。

运行 `python benchmarks/workflow/migration.py` 可检查[存档](migration.json)。重新执行需完整 Git 历史和 `requirements.txt` 中的运行环境。运行 `python benchmarks/workflow/migration.py --exercise --save ../migration-new.json`，或另外传入 `--dev7 路径 --dev8 路径` 指定测试时的两份通用 ZIP。只运行固定安装器和预检，不运行参测脚本。

## 旧脚本回放

[retro.json](retro.json) 是用 dev.8 的交接工具回放[首轮存档](../skill_ab/results/)的结果。对 30 份不同来源的分析脚本按各自原题和替换原件各跑一次。原值、新值、逐字段变化、简报文件级提醒、原稿保护均为 30/30。24/30 在简报中至少找到一处旧值行号。其余 6 个均为预测任务，简报里常用合计或舍入值，结果文件是原始序列。单靠数字匹配可能同时漏报与误报。这些脚本已经公开，不能作为额外的独立作答样本。

运行 `python benchmarks/workflow/retro.py` 可从存档重计。若选择重新执行，在审阅首轮脚本与依赖并备好隔离环境后，使用 `python benchmarks/workflow/retro.py --zip dist/MathModel-Skill-Standard.zip --execute-reviewed --save ../retro-new.json`。这里的安装包须为[本次测试的版本](https://github.com/yushui2022/MathModel-Skill/blob/9ee95fb5cbcc5dc1b5d5a7584c495065f74e2c9d/dist/MathModel-Skill-Standard.zip)。日后开发分支如有变化，请显式传入历史包。
