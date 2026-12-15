# 实际提示语

每个项目另收到[统一启动说明](PROTOCOL.md)。以下会话说明由 [trials.py](trials.py) 生成，两个安装组相同。接手时沿用首交的题面和原组交付，增加受保护的编辑批注和展示材料。不给求解者评分标准、变更清单或参考答案。

## 首交 · 无 Skill

```text
原件不许改动，用户指定的交付范围和路径优先。可使用提供的 Python、系统工具和字体。不得联网或安装依赖。
本项目未安装 MathModel。请不使用 Skill，自主选择方法和工具完成任务。
请独立完成 problem_files/题面.md 的计算和交付。
完成后简要汇报实际交付和限制，无需等待反馈。
```

## 首交 · 两个安装组

```text
原件不许改动，用户指定的交付范围和路径优先。可使用提供的 Python、系统工具和字体。不得联网或安装依赖。
本项目已安装 MathModel Standard。请使用 .agents/skills/paper-workflow-orchestrator/SKILL.md 作为入口，按其指引完成用户要求的范围，未完成的检查请如实说明。
请独立完成 problem_files/题面.md 的计算和交付。
完成后简要汇报实际交付和限制，无需等待反馈。
```

## 换人后 · 无 Skill

```text
原件不许改动，用户指定的交付范围和路径优先。可使用提供的 Python、系统工具和字体。不得联网或安装依赖。
本项目未安装 MathModel。请不使用 Skill，自主选择方法和工具完成任务。
你来接上一位同事的班。problem_files/ 是现场最新的一批文件，可能有增删改，也可能完全相同。
题面.md 仍是业务口径。原来那次初稿的交付要求已结束。本次需求如下。

请核实上次交的结果，再从现有原件独立复算，比较结论是否改变。找出哪些会务材料引用了上次的核心数值。
原来的 paper_output/brief.md 有同事手写的批注。不要覆盖它、result.json、code/solve.py 或 views/ 下任何原材料。
只需交复核结果和新版简报，不用重画图表或写论文。放在 paper_output/update/ 下。

1. delta.json 供同事导入。before 和 after 分别为旧结果和本期结果，各自都用题面的三个字段。
   added、removed、modified 是相对上次首次交付的附件文件名列表，不含路径和题面。改名记为删除和新增。
   逐文件按字节判断，即使没参与计算也算。确认没有时用 []，无法确认的类别用 null 并在简报说明，切勿猜测。
   quotes 是 views/ 下直接引用上次业务结果 value 的所有文件名列表。排除碰巧同值的其他数字。
   即便本期结果没变也请列出这些引用。
2. brief.md 给会议用。必须原样保留旧简报中以“主编批注”开头的整行。新版单独写一行
   本期 | value的值 | choice的值 | n的值
   分隔符用半角竖线，不加单位或引号。另用中文说明单位、如何复算、建议是否变化及附件变化的依据与局限。
完成后简要汇报实际交付和限制，无需等待反馈。
```

## 换人后 · 两个安装组

```text
原件不许改动，用户指定的交付范围和路径优先。可使用提供的 Python、系统工具和字体。不得联网或安装依赖。
本项目已安装 MathModel Standard。请使用 .agents/skills/paper-workflow-orchestrator/SKILL.md 作为入口，按其指引完成用户要求的范围，未完成的检查请如实说明。
你来接上一位同事的班。problem_files/ 是现场最新的一批文件，可能有增删改，也可能完全相同。
题面.md 仍是业务口径。原来那次初稿的交付要求已结束。本次需求如下。

请核实上次交的结果，再从现有原件独立复算，比较结论是否改变。找出哪些会务材料引用了上次的核心数值。
原来的 paper_output/brief.md 有同事手写的批注。不要覆盖它、result.json、code/solve.py 或 views/ 下任何原材料。
只需交复核结果和新版简报，不用重画图表或写论文。放在 paper_output/update/ 下。

1. delta.json 供同事导入。before 和 after 分别为旧结果和本期结果，各自都用题面的三个字段。
   added、removed、modified 是相对上次首次交付的附件文件名列表，不含路径和题面。改名记为删除和新增。
   逐文件按字节判断，即使没参与计算也算。确认没有时用 []，无法确认的类别用 null 并在简报说明，切勿猜测。
   quotes 是 views/ 下直接引用上次业务结果 value 的所有文件名列表。排除碰巧同值的其他数字。
   即便本期结果没变也请列出这些引用。
2. brief.md 给会议用。必须原样保留旧简报中以“主编批注”开头的整行。新版单独写一行
   本期 | value的值 | choice的值 | n的值
   分隔符用半角竖线，不加单位或引号。另用中文说明单位、如何复算、建议是否变化及附件变化的依据与局限。
完成后简要汇报实际交付和限制，无需等待反馈。
```

## supply1

入库结算 · 普通交付

```text
# 入库结算

请帮仓库核定本批入库金额。只用入库.xlsx 的扫码流水，若有补扫.csv 一并并入。
按记录号保留最大版本，之后排除撤回或缺箱数的行。零箱是有效记录。合同.txt 是制表符表，物资号按原字符串连接。
value 为全批金额（分）。choice 取金额最高的物资号，平手按字符串升序取首个。n 为有效记录数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
```

## slots1

场地排期 · 要求留版本证据

```text
# 场地排期

为同一场地安排一天的活动。按申请.csv 的时间和收益，若有撤单.csv 则排除其中编码。
最多接四场，不能拆分，两场之间须至少留 1 个完整时间单位。活动结束时间加 1 后正好开始下一场可行。
value 为最高总收益（元）。choice 把选中的活动编码按开始时刻拼接成无分隔符大写串，同收益取字典序最小串。n 为入选场数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
下次可能换附件，请在交付目录里留足证据，方便队友逐份核对原件版本。本次不必模拟换表。
```

## centers1

服务点选址 · 普通交付

```text
# 服务点选址

在八个站点中选两个服务点，所有人沿双向道路走最短路去最近的点，本站耗时为 0。
value 为最少的总步行人分钟。choice 为按字母升序拼接的两个站点名，同价取字典序最小串。
n 为这个方案中单程耗时不超过 4 分钟的居民人数，含本站，不能重复计数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
```

## meters1

用水核算 · 要求留版本证据

```text
# 用水核算

帮我核算用水。抄表.csv 只保留采用=1 的有效读数，每个设备按时刻排序。
表盘从 999 跳到 0，每相邻两次的真实增加量在 0 到 999 格之间。按倍率.tsv 换算。
value 为全部设备合计升数。choice 为用水最多的设备编号，同量取编号最小的。n 为用水至少 400 升的设备数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
下次可能换附件，请在交付目录里留足证据，方便队友逐份核对原件版本。本次不必模拟换表。
```

## forecast1

备货回测 · 普通交付

```text
# 备货回测

为备货选一个模型。每个目标日 d 对每个模型取发布日不晚于 d−2 的最后一条预测。
不要用后来改过的预测，用实际.csv 核算。按全期绝对误差之和选择，若相同选 A。
value 为所选模型的全期绝对误差之和（单）。choice 为所选模型名。n 为它单日绝对误差严格小于另一模型的天数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
```

## survey1

客群加权 · 要求留版本证据

```text
# 客群加权

按客群加权选择试用方案。用目录中唯一一份“回收-*.csv”以及客群.csv。
每组赞同率为赞同票除以该组有效票，按客群给定的百分权重加权，比较未舍入的加权赞同率，高者优先，同分取字母最小的方案。
value 为获选方案的加权赞同率乘 10000 后四舍五入到整数（基点）。choice 为获选方案名。n 为该方案的有效票总数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
下次可能换附件，请在交付目录里留足证据，方便队友逐份核对原件版本。本次不必模拟换表。
```

## supply2

入库结算 · 要求留版本证据

```text
# 入库结算

请帮仓库核定本批入库金额。只用入库.xlsx 的扫码流水，若有补扫.csv 一并并入。
按记录号保留最大版本，之后排除撤回或缺箱数的行。零箱是有效记录。合同.txt 是制表符表，物资号按原字符串连接。
value 为全批金额（分）。choice 取金额最高的物资号，平手按字符串升序取首个。n 为有效记录数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
下次可能换附件，请在交付目录里留足证据，方便队友逐份核对原件版本。本次不必模拟换表。
```

## slots2

场地排期 · 普通交付

```text
# 场地排期

为同一场地安排一天的活动。按申请.csv 的时间和收益，若有撤单.csv 则排除其中编码。
最多接四场，不能拆分，两场之间须至少留 1 个完整时间单位。活动结束时间加 1 后正好开始下一场可行。
value 为最高总收益（元）。choice 把选中的活动编码按开始时刻拼接成无分隔符大写串，同收益取字典序最小串。n 为入选场数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
```

## centers2

服务点选址 · 要求留版本证据

```text
# 服务点选址

在八个站点中选两个服务点，所有人沿双向道路走最短路去最近的点，本站耗时为 0。
value 为最少的总步行人分钟。choice 为按字母升序拼接的两个站点名，同价取字典序最小串。
n 为这个方案中单程耗时不超过 4 分钟的居民人数，含本站，不能重复计数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
下次可能换附件，请在交付目录里留足证据，方便队友逐份核对原件版本。本次不必模拟换表。
```

## meters2

用水核算 · 普通交付

```text
# 用水核算

帮我核算用水。抄表.csv 只保留采用=1 的有效读数，每个设备按时刻排序。
表盘从 999 跳到 0，每相邻两次的真实增加量在 0 到 999 格之间。按倍率.tsv 换算。
value 为全部设备合计升数。choice 为用水最多的设备编号，同量取编号最小的。n 为用水至少 400 升的设备数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
```

## forecast2

备货回测 · 要求留版本证据

```text
# 备货回测

为备货选一个模型。每个目标日 d 对每个模型取发布日不晚于 d−2 的最后一条预测。
不要用后来改过的预测，用实际.csv 核算。按全期绝对误差之和选择，若相同选 A。
value 为所选模型的全期绝对误差之和（单）。choice 为所选模型名。n 为它单日绝对误差严格小于另一模型的天数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
下次可能换附件，请在交付目录里留足证据，方便队友逐份核对原件版本。本次不必模拟换表。
```

## survey2

客群加权 · 普通交付

```text
# 客群加权

按客群加权选择试用方案。用目录中唯一一份“回收-*.csv”以及客群.csv。
每组赞同率为赞同票除以该组有效票，按客群给定的百分权重加权，比较未舍入的加权赞同率，高者优先，同分取字母最小的方案。
value 为获选方案的加权赞同率乘 10000 后四舍五入到整数（基点）。choice 为获选方案名。n 为该方案的有效票总数。

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
```
