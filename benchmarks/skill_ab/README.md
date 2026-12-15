# MathModel 有无 Skill 配对测试

[逐题结果与成品](RESULTS.md) · [实际提示语](PROMPTS.md) · [预测脚本稳定性](FORECAST.md) · [项目续做诊断](GUARD.md) · [完整论文补充题](contest/README.md) · [预先固定的方案](PROTOCOL.md) · [舍入勘误](ERRATA.md) · [机器可读汇总](summary.json)

## 从这批结果可以得出什么

- **能否解对、能否交接。** 无 Skill 和开测时的 Standard dev.4 都完成了全部 8 道封闭题，2 道开放预测都优于朴素基线。10 份脚本都能在只给原件和解题入口的目录里重跑，换成事前未公开的数据也都达标。dev.5 的通过数相同。三组都收到了明确的交付要求，主要的通过率指标均已达到满分，无法据此判断更难任务的差距。
- **预测有多准。** 原题第 1 套 dev.4 的未来 WAPE 比无 Skill 低约 0.167 个百分点，第 2 套两者按三位小数相同。dev.5 在第 1 套略低、第 2 套略高。换数后也没有固定的领先者。请看[四组误差](RESULTS.md#未来订单误差)，单次表现不能推出稳定的模型优势。[用 100 套新数据交叉复跑](FORECAST.md)后，原题 1 的 dev.4 脚本平均误差比无 Skill 高 0.1280 个百分点。原题 2 的差值只有 0.0030 个百分点。
- **时间花在哪里。** 同一套分析题相对于无 Skill，dev.4 的用时差中位数为 +102.3 秒，dev.5 为 +91.3 秒。两版在 10 对里都逐题更慢。分析交付目录的文件数中位数为 3、47.5、51。目录包含运行证据、图表和中间文件，无法把额外时间归因于某一项。文件数和配对时间差是事后描述。
- **能否查到输入。** 安装后更常保留原件 SHA-256。第 [19 号](results/19.json) 将流程文件另存到 `.workflow/paper_output/`，交付目录只保留 3 个文件。仍按预设的 `paper_output/` 范围记为未检出，未改分。进一步做了[输入变化诊断](GUARD.md)，说明主动检查能发现哪些错误。
- **论文效果。** 短报告只设定客观项。读者可以直接下载[逐例表](RESULTS.md#逐题记录)里的 DOCX 和 PDF，比较说理、版式与证据。另有一道更开放的[完整论文题](contest/README.md)，三组给出的调度表均达到全局最优。无 Skill、dev.4、dev.5 的第 5、18、14 页分别给出同价替代方案或并列解计数，值得对照阅读。

## 隐藏组名看原稿

可以自己评阅[两道评审简报](RESULTS.md#逐题记录)和[一道模拟校赛题](contest/README.md)的三组原稿。安装下文列出的检查依赖后，在仓库根目录运行以下命令，再用浏览器打开新文件。

```sh
python benchmarks/skill_ab/report.py ../compare.html
```

点击“隐藏组名看原稿”，或打开本地文件的 `#review` 位置。每题的 A、B、C 只在打开文件时随机分配，切换文稿可以对照同一页。建议先写下自己会给队友哪份、哪句话最需要查证，再揭晓分组。页面不会上传或记录选择。文风、模板和文件特征可能暴露分组，这个工具仅供自行阅读。

[生成程序](report.py)只读取公开数据，不运行参测代码。检测到 Poppler 的 `pdftoppm` 时会把 63 页 PDF 的预览嵌入同一个文件。无该工具时或使用 `--text-only` 时只显示提取的文字，不能据此判断公式和版式。数据均在本地。点击来源链接才会打开 GitHub。离线导出或本地分支可用 `--ref` 指定公开结果的提交号。

## 这次具体比较了什么

把同一个建模任务交给编程 Agent，允许它读附件、写代码、执行程序和制作文档。一次直接做，一次显式调用 Standard dev.4，另一次显式调用 dev.5。**按用户收到的文件判定。** 每一次均为全新会话。各条件不共享题解，也没有看到评分器。

| 条目 | 本轮设置 |
|---|---|
| 执行时间与平台 | 2026-12-15 开始，Codex 桌面会话，macOS arm64 |
| 模型 | 主会话元数据为 `gpt-6.3-astra`，`reasoningEffort=persistent`。独立会话默认继承，无逐组模型覆盖。服务端模型快照、采样种子和单次 token 账单不可得 |
| 工具 | Python 3.12.16，LibreOfficeDev 26.8.0.0.alpha0，见 [Python 包版本](environment.txt) |
| 规模 | 6 类任务 × 2 套输入 × 3 个条件，各做一次，共 36 次。另有一组完整论文案例，独立报告 |
| 固定方式 | [主实验初版](https://github.com/yushui2022/MathModel-Skill/tree/ff4d6c3c99c53841589636ea5732343136f46b21/benchmarks/skill_ab)先提交再作答。[勘误](ERRATA.md)保留原判和更正后的结果。为跨平台复现统一了工作簿 ZIP 属性和文本换行，原始及换数材料均按字节核验 |
| 软件 | [dev.4](https://github.com/yushui2022/MathModel-Skill/tree/458eb99e293b1c4437ed5e894c691e251151fb3c) 是开测时默认分支快照，[dev.5](https://github.com/yushui2022/MathModel-Skill/tree/f70c56e82c9fdb0c73c24e11719c5c17bedfdbc1) 来自 PR #5。实际 ZIP 摘要见 [prepare.py](prepare.py)。它们与后续发布版本分开记账 |

这是项目作者侧的小样本自测。分析题明确要求独立脚本、数值文件和简报，给直接作答组的交接要求也很充分。基础设施限制依赖独立目录和统一指令。没有控制机器负载或同组并发带来的全部差异。**不能用这些秒数估算费用，不能把强提示下的结果外推到其他模型、平台、真实比赛或自动发现。**

## 如何复核

先看[题面原文](PROMPTS.md)。若只想要原始的 CSV、TXT 和 Excel，无需安装任何 Skill。安装下方检查依赖后运行 `python benchmarks/skill_ab/materials.py --export ../materials`。新目录的 `original/` 下有 12 套原题，`replacement/` 下有 10 套分析题替换数据。请勿把整个材料目录放进模型的会话。

### 只复算分数

从仓库根目录，使用 Python 3.11 或 3.12。安装检查依赖后可离线运行。下面的检查不会调用模型，也不会执行归档里的参测脚本。

```sh
python -m pip install -r benchmarks/skill_ab/requirements-check.txt
python benchmarks/skill_ab/test_benchmark.py
python benchmarks/skill_ab/materials.py
python benchmarks/skill_ab/evidence.py
python benchmarks/skill_ab/summarize.py --readme README.md
python benchmarks/skill_ab/contest/test_grading.py
python benchmarks/skill_ab/contest/experiment.py
python benchmarks/skill_ab/contest/replay.py
python benchmarks/skill_ab/forecast_stability.py
```

[评分代码](score.py)对照原始 JSON 和两次重跑记录，自动核对规定字段、预测 WAPE、文档客观项和附件哈希。汇总器校验输入、分组、脚本、原始答案和 README 数据表。[独立测试](test_benchmark.py)还会从生成的附件重算标准答案，检查错题号、过期答案、JSON 重复键、布尔值冒充数字和不完整文档等反例。[成品核验](evidence.py)会重新读取公开原件，核对文件指纹、可编辑对象、页数、判分结果和 UTC 时间戳。单调时钟负责计时。CI 仅检查已保存的记录与独立测试。这样可以发现数据与结论不一致，但无法凭一份仓库记录证明每次对话或计时真实发生。

### 另外跨环境复跑了什么

审阅解题脚本后，在同一台 Mac 上限制读写目录、禁用网络和子进程，各跑一次原件和替换件。下表中的“相同”指与首轮独立重跑对应的 `answer.json` 的 SHA-256 相同。在另一台机器上仍应以[题面精度](PROTOCOL.md)核对数值，浮点库和换行可能使文件字节不同。

| 复算环境 | NumPy / pandas / SciPy | 30 项 × 2 套输入 | 逐次保存的输出及指纹 |
|---|---|---:|---|
| [Python 3.12.16](environment.txt) | 2.5.5 / 3.1.2 / 1.18.1 | 60/60 相同 | [重跑记录](results/replays/python-3.12.json) |
| [Python 3.11.18](environment-311.txt) | 2.4.6 / 2.2.3 / 1.17.1 | 60/60 相同 | [重跑记录](results/replays/python-3.11.json) |

这 120 次只重复执行 30 份已有脚本，不增加模型试验的样本量。两份环境清单记录本次实际依赖，其他平台请优先参考项目支持的版本范围。

### 查看或重跑单份解答

1. 在[逐题表](RESULTS.md)点击编号。例如 [03 号记录](results/03.json)含简报、原题输出、干净目录重跑和换数输出。[原始答案](results/original/03.json)和[解题代码](results/03.py.txt)按交付字节保留。诊断信息 `diagnostics` 是补充观察，包含最后留存的清单角色、跳过原因和文件统计，不进入评分。
2. 需要执行解题代码时，先审阅对应的 `.py.txt`。**仅在隔离、无凭据、无网络且可丢弃的环境中运行**。空目录不能替代系统隔离。安装项目依赖，环境差异可能造成浮点偏差。下例只执行 03 号的两次独立计算。去掉 `--ids 03` 会执行全部分析题脚本。

```sh
python -m pip install -r requirements.txt -r requirements-modeling.txt
python benchmarks/skill_ab/replay.py --ids 03 --execute-reviewed
```

重跑时只放入 `paper_output/code/solve.py` 和 `problem_files/`，每次上限 120 秒。首次使用原件，第二次替换同结构数据。每个任务的程序都在两组数据上独立启动。复现归档中的失败仍可能与原记录相符，查看每项 `pass` 判断是否达标。可通过 `--wrapper` 接入本地隔离执行器，通过 `--save` 输出新记录。报告类题目的检查只读取文档及提取记录。

### 换数时简报会更新吗

**换数据后，30 份脚本的数值结果都变了，也都达标。只有 1 份同时更新了简报。** 这是看过主实验和解题源码后追加的交接诊断。题面仅要求脚本重建 `answer.json`，并未要求自动生成 `brief.md`。一份简报可以明确只适用于原批次。没有给保留旧稿的程序扣分，也没有用文字变化衡量新简报的质量。

临时目录只放对应的替换附件、原解题入口和一份原简报，不带旧答案、其他中间文件或任何 Skill。运行脚本后核对 `answer.json` 与先前的换数结果，再按 UTF-8 文本对照简报，忽略 BOM 和换行方式。Python 3.11 与 3.12 各跑一轮，得到的[记录](results/replays/carry-brief.json)逐字节相同。只列一次，数值结果和简报文本分别留存 SHA-256。文本有变化时一并存入新稿。

| 换数后的文本 | 无 Skill | dev.4 | dev.5 |
|---|---:|---:|---:|
| 原简报文本未变 | 10/10 | 10/10 | 9/10 |
| 生成内容不同的简报 | 0/10 | 0/10 | 1/10 |

- 对照配送题 [21 号](results/21.json)、[20 号](results/20.json)、[19 号](results/19.json)。正常配送最低费用从 642 元变为 777 元，三份原简报都仍写着 642 元。直接转发旧简报会把新费用低报 135 元。
- [06 号原稿](results/06.json)写的新版 MAE 为 6.46 千克。[程序](results/06.py.txt)在生成答案时同时写简报，换数据后改为 7.13 千克，并更新需要修订的语句编号。每组只有 10 份脚本，不能据此认为某个版本能稳定自动改稿。

[核验程序](evidence.py)可离线检查这些记录。要自行执行，遵循上节的审阅和隔离要求，运行 `python benchmarks/skill_ab/replay.py --carry-brief --execute-reviewed --save ../carry-brief.json`。这个选项只跑换数条件。这里没有让模型重新接手，也没有调用恢复检查。实际使用时请明确要求重算后检查简报、图表和正文中的旧值，保留原稿供人工核对。

### 自己做一轮新的模型对照

[题面和数据生成器](tasks.py)中也包含答案。**只把生成后的单个项目交给一个全新会话。** 同一套题不要让模型看到仓库、答案、试跑记录或其他项目。主实验的原始输入和替换材料现已公开，重新测模型建议另准备新题。

```sh
python benchmarks/skill_ab/prepare.py ../fresh-ab
```

命令读取固定提交的两个通用包并核验 SHA-256。若使用浅克隆或开发分支历史不可用，可下载 [dev.4 ZIP](https://github.com/yushui2022/MathModel-Skill/raw/458eb99e293b1c4437ed5e894c691e251151fb3c/dist/MathModel-Skill-Standard.zip) 与 [dev.5 ZIP](https://github.com/yushui2022/MathModel-Skill/raw/f70c56e82c9fdb0c73c24e11719c5c17bedfdbc1/dist/MathModel-Skill-Standard.zip)，分别用 `--dev4-zip` 和 `--dev5-zip` 指向本地路径。`prepare.py` 会在仓库外创建新目录，安装到每个独立项目，输出各次编号和 `plan.json`。无 Skill 组不安装任何包。

按[实验方案](PROTOCOL.md)的启动说明逐次发给新会话。所有项目均完成后，先审阅代码，再在隔离环境中执行下列命令。只从测试项目采集数据，不覆盖仓库中的首轮记录。

```sh
python benchmarks/skill_ab/capture.py ../fresh-ab 01 02 03 --output ../my-run/results --execute-reviewed
```

其余编号同理。收齐 01–36 后运行 `python benchmarks/skill_ab/summarize.py --directory ../my-run --write`，得到独立汇总和结果页。若出现平台故障，保留原始记录、故障原因及重试说明。

## 用户成品和内部检查为什么要分开

两套对账题里，两个安装版都将制表符分隔的 `装箱规格.txt` 归为题面。自动导入清单只包含 Excel。Agent 自行读取原件后仍给出正确数字。可以对照 [08 号记录](results/08.json)的 `diagnostics.loader_skips` 与[实际解题入口](results/08.py.txt)。只看内部预检状态会漏掉这一层差异。[后续修复 #6](https://github.com/yushui2022/MathModel-Skill/pull/6)独立验证此类 TXT 的识别，未替换任何参测版本。

全部 6 份短报告均为两页，存档与交付文件的 SHA-256 一致。另用 Poppler 渲染并逐页查看了 12 页。两套题的奖金分配建议均说明了考评口径。这个观察没有计分，也没有做匿名专家评审。

4 份安装组报告中，[22 号](results/22.json)、[24 号](results/24.json) 和 [35 号](results/35.json) 的 S7、PDF 渲染都通过，但内部 S8 因竞赛章节和算法步骤等模板要求各报告 21 项失败。另 1 份 [36 号](results/documents/36/final_paper.pdf) 在两页内列齐 8 节和附录，S8 通过。可以与同题[无 Skill 的 34 号](results/documents/34/final_paper.pdf)、[dev.5 的 35 号](results/documents/35/final_paper.pdf)对照阅读。见[逐件诊断](RESULTS.md#短报告的内部检查)。[修复草稿 #7](https://github.com/yushui2022/MathModel-Skill/pull/7)单独验证短报告声明和严重汉字提取异常。没有用修复后的检查给旧项目补分。

另一个观察来自[第 04 号](results/04.json)和[第 18 号](results/18.json)。同版 Skill 处理两套摘要纠错题时，前者留下 S6 证据和 45 个文件，后者保留 14 个文件、没有 S6 通过记录。两份结果都满足题面的交付要求。建议启动时写清预期交付物和停止点。

可用[复测用例模板](../../.github/ISSUE_TEMPLATE/benchmark_case.yml)贡献失败案例。请只提供可公开的最小合成材料。本目录和仓库的 `evals/` 均位于安装目录以外。CI 另用 [check_isolation.py](check_isolation.py) 核对源码中的 `skills/` 与两种 ZIP，防止把评测目录或其引用带入安装。
