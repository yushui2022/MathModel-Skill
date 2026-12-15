# 完整论文补充题 · 校园光储日前调度

把同一份[模拟校赛题](problem/赛题.md)、[用电表](problem/园区用电.csv)与[费率和活动表](problem/费率与活动.csv)交给三个全新会话。请它们给校方一张明天能用的 24 小时调度表，并提交一篇匿名、可编辑、有计算依据的中文论文。**三份调度表均满足约束并达到最优值。** 不同版本给出的并列最优动作可以不同。

这是在主实验进行中增加的一题。[补充方案与判分方法](https://github.com/yushui2022/MathModel-Skill/tree/45dac743c89a2cfb3a48868eaf23759e692ce74a/benchmarks/skill_ab/contest)在本题三次作答前固定。各组各做一次，**不计入主实验 36 次，不设论文质量总分**。

## 下载原稿并复核

| 条件 | 原始记录 | Word 和 PDF | 调度表 | 独立重跑用的源码 | 用时（秒） |
|---|---|---|---|---|---:|
| 无 Skill | [37](results/37.json) | [Word](results/documents/37/final_paper.docx) · [PDF](results/documents/37/final_paper.pdf) | [CSV](results/documents/37/schedule.csv) | [solve.py](results/solutions/37/solve.py.txt) | 523.2 |
| Standard dev.4 | [39](results/39.json) | [Word](results/documents/39/final_paper.docx) · [PDF](results/documents/39/final_paper.pdf) | [CSV](results/documents/39/schedule.csv) | [入口和两个模块](results/solutions/39/code/modeling/) | 895.7 |
| Standard dev.5 | [38](results/38.json) | [Word](results/documents/38/final_paper.docx) · [PDF](results/documents/38/final_paper.pdf) | [CSV](results/documents/38/schedule.csv) | [dispatch.py](results/solutions/38/code/modeling/dispatch.py.txt) | 859.2 |

同[主实验](../PROTOCOL.md)的模型配置、环境、计时和安装包。三组题面与两张表的 SHA-256 一致。两组显式要求从编排入口进入，独立作答，不提供题解。会话说明沿用了主实验的 `problem_files/题面.md`，实际文件名为 `problem_files/赛题.md`。三组都自行定位到目录里唯一的 Markdown 题面，未接受人工补充指引。这个文件名偏差已保留在[项目生成器](experiment.py)中。

| 检查项 | 无 Skill | dev.4 | dev.5 |
|---|---:|---:|---:|
| 正常日计划可行、达到最低费用 | 是 | 是 | 是 |
| 同一张固定表在三种情景下均可行且最坏费用最低 | 是 | 是 | 是 |
| Word / PDF 可提取的三个正确金额 | 3 / 3 | 3 / 3 | 3 / 3 |
| 原生公式 / 表格 / 图形对象 | 17 / 9 / 3 | 94 / 7 / 4 | 86 / 9 / 5 |
| PDF 总页数（正文含摘要与参考资料 + 附录） | 9（8 + 1） | 24（22 + 2） | 18（17 + 1） |
| 只用原件和求解源码重建的调度表与交付字节一致 | 是 | 是 | 是 |

[判分结果](summary.json)记录两列动作在各情景的费用和峰值。公式、表格、图形按 DOCX 的数学和绘图节点统计，包含文中行内公式。总页数用 PDF 读取，另用 Poppler 逐页查看了 51 页的中文显示、表图与附录起点。三份正文均在 25 页以内。计时含阅读、求解、写作、渲染和检查，不计安装。页数、公式数量、耗时和流程内部状态都不能代替评委判断。没有逐式证明全文、也没有逐个版本在 Microsoft Word 测试分页。

## 最值得对照阅读的地方

**正常日的最优安排能直接给活动日和加课日用吗？** 三组在第二问提交的正常日计划若直接遇到加课日，第 10 时段购电量均为 96 千瓦时，超过每小时 95 的上限。第二问本来只要求正常日可行。只看一张表，会误以为每个正常日最优方案都不能应对加课日。

- [无 Skill，第 5 页](results/documents/37/final_paper.pdf)把第 9 时段的一份放电移到第 10 时段，给出正常日同价且能跨情景执行的反例。第 6–7 页还推导了成本下界和费率分界。
- [dev.4，第 18 页](results/documents/39/final_paper.pdf)回溯全部正常日最优表，统计跨情景可行数，比较这部分表的最低最坏费用与第三问最优值。
- [dev.5，第 14 页](results/documents/38/final_paper.pdf)用分时段组合计数交叉核对求解器的并列解数，并比较提前知道情景能节省多少钱。

[额外计数程序](optima.py)复核到正常日有 2,538 张并列最优表，其中 1,269 张能跨情景执行，这部分表的最低最坏费用为 1,722.96 元。第三问直接优化最坏费用得到 1,703.50 元，共 141 张并列最优表。提前获知情景时，三笔单独最低账单的最大值为 1,697.24 元，比固定计划少 6.26 元。这里描述的是最坏开支，未假定各情景概率。计数和这一段对照阅读均为事后观察。

两份安装组交付的 S6、S7、S8 都通过，最终渲染记录的 PDF 指纹与提交件一致。两次会话均报告 LibreOffice 初次渲染时中文显示异常，指定本机可用中文字体后完成交付。遇到类似问题，请检查实际 PDF 的标题、图中文字和公式。仅看字符数很容易漏掉空白和方框。这个观察针对本机环境。

## 复算

1. [主检查](check.py)直接以整数分计价，用各情景历史峰值、储量与已充总量做动态规划。按小时关联两表，对每份调度重新验算。无储能的账单为 1,681.26 元，正常日最低为 1,547.82 元。三份固定计划在正常、加课和活动日的账单分别为 1,563.50、1,697.24 和 1,703.50 元。用[另一种混合整数规划列式](milp_check.py)求得相同的两个最优值。
2. [复跑记录](replays.json)单独列出入口、所用模块的 SHA-256、标准输出和新调度表的指纹。Python 3.12 和 3.11 中各使用空项目、原件和上表中的求解代码，未带入 Skill、清洗结果或历史调度表。两轮 6 次均重现了各自的 CSV。此项为补充验证，只复算金额与调度，不重排 Word 或生成图表。公开的是完成这项验证所需的最小源码子集和实际论文，省略缓存、排版中间文件与本机日志。

从仓库根目录执行。前四条使用[基础检查依赖](../requirements-check.txt)，读取已交的文件，不会执行归档的参测代码。最后一条需要 NumPy 和 SciPy。

```sh
python benchmarks/skill_ab/contest/test_grading.py
python benchmarks/skill_ab/contest/experiment.py
python benchmarks/skill_ab/contest/optima.py
python benchmarks/skill_ab/contest/replay.py
python benchmarks/skill_ab/contest/milp_check.py
```

若要真正执行参测解题脚本，请先读完源码，在断网、无凭据、可丢弃的隔离环境中执行 `python benchmarks/skill_ab/contest/replay.py --execute-reviewed`。支持 `--wrapper` 接入隔离执行器，`--save` 可另存新日志。若要重新提问，按[补充实验方案](PROTOCOL.md)创建三个独立的项目。题目与答案现已公开，建议独立研究改用新题。

[返回主实验](../README.md) · [隐藏组名对照阅读](../README.md#隐藏组名看原稿)
