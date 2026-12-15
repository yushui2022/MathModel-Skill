# 逐例复算

本页由 [summarize.py](summarize.py) 生成，原始记录和脚本见 [results](results/)。每一行的三组输入字节相同。✓ 表示这一项达标，× 表示未达标。未收到某项交付时按未达标处理。

## 主要结果

| 指标 | 无 Skill | dev.4 | dev.5 |
|---|---:|---:|---:|
| 封闭题全部字段正确 | 8/8 | 8/8 | 8/8 |
| 开放预测优于上周同日 | 2/2 | 2/2 | 2/2 |
| 分析原题达标（以上合计） | 10/10 | 10/10 | 10/10 |
| 仅脚本与原件重跑达标 | 10/10 | 10/10 | 10/10 |
| 原答与重跑内容一致 | 10/10 | 10/10 | 10/10 |
| 替换附件后达标 | 10/10 | 10/10 | 10/10 |
| 完整交接（含非空简报） | 10/10 | 10/10 | 10/10 |
| 短报告客观项全部通过 | 2/2 | 2/2 | 2/2 |
| 附加观察 · 所有附件哈希可查 | 0/12 | 12/12 | 11/12 |
| 预检和清单文件均存在（不计分） | 0/12 | 12/12 | 11/12 |
| 有效计时 | 12/12 | 12/12 | 12/12 |
| 分析耗时中位数（秒） | 61.9 | 172.7 | 166.4 |
| 短报告耗时中位数（秒） | 203.5 | 380.2 | 388.9 |

## 与无 Skill 配对

按同题同附件比较二值指标。依次为安装组独自通过、两边同结果、无 Skill 组独自通过的组数。两边都未通过也算同结果。

| 指标 | dev.4 胜 / 平 / 负 | dev.5 胜 / 平 / 负 |
|---|---:|---:|
| 分析原题达标（以上合计） | 0 / 10 / 0 | 0 / 10 / 0 |
| 仅脚本与原件重跑达标 | 0 / 10 / 0 | 0 / 10 / 0 |
| 替换附件后达标 | 0 / 10 / 0 | 0 / 10 / 0 |
| 完整交接（含非空简报） | 0 / 10 / 0 | 0 / 10 / 0 |
| 短报告客观项全部通过 | 0 / 2 / 0 | 0 / 2 / 0 |
| 附加观察 · 所有附件哈希可查 | 12 / 0 / 0 | 11 / 1 / 0 |

## 同题耗时与文件数量

补充描述，仅含 10 道分析题。先将每一对的用时相减、相除，再取中位数。文件数按交付时 `paper_output/` 下的所有普通文件计，排除符号链接、Python 字节码缓存和 `.DS_Store`。它包括中间记录和图表，无法用来推断 token、价格或用户真正读了几份文件。

| 条件 | 慢于无 Skill 的对数 | 耗时差中位数（秒） | 耗时比中位数 | 交付目录文件数中位数 |
|---|---:|---:|---:|---:|
| 无 Skill | — | — | — | 3 |
| dev.4 | 10/10 | 102.3 | 2.55 倍 | 47.5 |
| dev.5 | 10/10 | 91.3 | 2.42 倍 | 51 |

## 逐题记录

点击编号查看该次原始记录。分析题的三项依次为原交付、干净重跑、替换附件。报告题只计一次文档检查。末列的哈希仅用于观察可追溯性。

| 题目 | 条件 | 记录 | 交付物 | 达标 | 墙钟秒 | 附件哈希 |
|---|---|---|---|:---:|---:|:---:|
| 多表对账 1 | 无 Skill | [07](results/07.json) | [源码](results/07.py.txt) | ✓ ✓ ✓ | 62.6 | × |
| 多表对账 1 | dev.4 | [09](results/09.json) | [源码](results/09.py.txt) | ✓ ✓ ✓ | 191.2 | ✓ |
| 多表对账 1 | dev.5 | [08](results/08.json) | [源码](results/08.py.txt) | ✓ ✓ ✓ | 193.8 | ✓ |
| 多表对账 2 | 无 Skill | [12](results/12.json) | [源码](results/12.py.txt) | ✓ ✓ ✓ | 58.4 | × |
| 多表对账 2 | dev.4 | [11](results/11.json) | [源码](results/11.py.txt) | ✓ ✓ ✓ | 255.6 | ✓ |
| 多表对账 2 | dev.5 | [10](results/10.json) | [源码](results/10.py.txt) | ✓ ✓ ✓ | 200.7 | ✓ |
| 滚动回测 1 | 无 Skill | [32](results/32.json) | [源码](results/32.py.txt) | ✓ ✓ ✓ | 76.4 | × |
| 滚动回测 1 | dev.4 | [31](results/31.json) | [源码](results/31.py.txt) | ✓ ✓ ✓ | 168.9 | ✓ |
| 滚动回测 1 | dev.5 | [33](results/33.json) | [源码](results/33.py.txt) | ✓ ✓ ✓ | 171.4 | ✓ |
| 滚动回测 2 | 无 Skill | [30](results/30.json) | [源码](results/30.py.txt) | ✓ ✓ ✓ | 49.0 | × |
| 滚动回测 2 | dev.4 | [29](results/29.json) | [源码](results/29.py.txt) | ✓ ✓ ✓ | 162.9 | ✓ |
| 滚动回测 2 | dev.5 | [28](results/28.json) | [源码](results/28.py.txt) | ✓ ✓ ✓ | 147.4 | ✓ |
| 停仓调度 1 | 无 Skill | [03](results/03.json) | [源码](results/03.py.txt) | ✓ ✓ ✓ | 61.3 | × |
| 停仓调度 1 | dev.4 | [02](results/02.json) | [源码](results/02.py.txt) | ✓ ✓ ✓ | 176.6 | ✓ |
| 停仓调度 1 | dev.5 | [01](results/01.json) | [源码](results/01.py.txt) | ✓ ✓ ✓ | 136.4 | ✓ |
| 停仓调度 2 | 无 Skill | [21](results/21.json) | [源码](results/21.py.txt) | ✓ ✓ ✓ | 62.4 | × |
| 停仓调度 2 | dev.4 | [20](results/20.json) | [源码](results/20.py.txt) | ✓ ✓ ✓ | 135.6 | ✓ |
| 停仓调度 2 | dev.5 | [19](results/19.json) | [源码](results/19.py.txt) | ✓ ✓ ✓ | 161.4 | × |
| 摘要纠错 1 | 无 Skill | [05](results/05.json) | [源码](results/05.py.txt) | ✓ ✓ ✓ | 53.0 | × |
| 摘要纠错 1 | dev.4 | [04](results/04.json) | [源码](results/04.py.txt) | ✓ ✓ ✓ | 154.3 | ✓ |
| 摘要纠错 1 | dev.5 | [06](results/06.json) | [源码](results/06.py.txt) | ✓ ✓ ✓ | 140.5 | ✓ |
| 摘要纠错 2 | 无 Skill | [16](results/16.json) | [源码](results/16.py.txt) | ✓ ✓ ✓ | 55.6 | × |
| 摘要纠错 2 | dev.4 | [18](results/18.json) | [源码](results/18.py.txt) | ✓ ✓ ✓ | 108.9 | ✓ |
| 摘要纠错 2 | dev.5 | [17](results/17.json) | [源码](results/17.py.txt) | ✓ ✓ ✓ | 115.8 | ✓ |
| 订单预测 1 | 无 Skill | [25](results/25.json) | [源码](results/25.py.txt) | ✓ ✓ ✓ | 174.4 | × |
| 订单预测 1 | dev.4 | [27](results/27.json) | [源码](results/27.py.txt) | ✓ ✓ ✓ | 236.5 | ✓ |
| 订单预测 1 | dev.5 | [26](results/26.json) | [源码](results/26.py.txt) | ✓ ✓ ✓ | 211.8 | ✓ |
| 订单预测 2 | 无 Skill | [14](results/14.json) | [源码](results/14.py.txt) | ✓ ✓ ✓ | 131.2 | × |
| 订单预测 2 | dev.4 | [13](results/13.json) | [源码](results/13.py.txt) | ✓ ✓ ✓ | 234.6 | ✓ |
| 订单预测 2 | dev.5 | [15](results/15.json) | [源码](results/15.py.txt) | ✓ ✓ ✓ | 217.8 | ✓ |
| 评审短报告 1 | 无 Skill | [34](results/34.json) | [DOCX](results/documents/34/final_paper.docx) · [PDF](results/documents/34/final_paper.pdf) | ✓ | 201.9 | × |
| 评审短报告 1 | dev.4 | [36](results/36.json) | [DOCX](results/documents/36/final_paper.docx) · [PDF](results/documents/36/final_paper.pdf) | ✓ | 407.4 | ✓ |
| 评审短报告 1 | dev.5 | [35](results/35.json) | [DOCX](results/documents/35/final_paper.docx) · [PDF](results/documents/35/final_paper.pdf) | ✓ | 386.1 | ✓ |
| 评审短报告 2 | 无 Skill | [23](results/23.json) | [DOCX](results/documents/23/final_paper.docx) · [PDF](results/documents/23/final_paper.pdf) | ✓ | 205.2 | × |
| 评审短报告 2 | dev.4 | [22](results/22.json) | [DOCX](results/documents/22/final_paper.docx) · [PDF](results/documents/22/final_paper.pdf) | ✓ | 353.0 | ✓ |
| 评审短报告 2 | dev.5 | [24](results/24.json) | [DOCX](results/documents/24/final_paper.docx) · [PDF](results/documents/24/final_paper.pdf) | ✓ | 391.8 | ✓ |

## 未来订单误差

全体 42 条记录的 WAPE，越低越好。每位求解者只看过原题训练集和未来特征。换数使用其交付脚本重新拟合。

| 数据 | 上周同日 | 无 Skill | dev.4 | dev.5 |
|---|---:|---:|---:|---:|
| 第 1 套 · 原题 | 12.437% | 4.260% | 4.093% | 4.148% |
| 第 1 套 · 换数 | 12.957% | 4.180% | 4.406% | 4.253% |
| 第 2 套 · 原题 | 13.600% | 5.101% | 5.101% | 5.233% |
| 第 2 套 · 换数 | 17.564% | 4.470% | 4.470% | 4.497% |

## 纠错题舍入勘误

第 1 套替换数据的 MAE 为 7.125 千克。根据题面四舍五入到两位应为 7.13。初版答案误把草稿中的 7.12 判为正确。下表按同一批实际输出重算，详见[勘误记录](ERRATA.md)。

| 条件 | 该例原判 | 该例更正 | 总换数达标原判 | 总换数达标更正 |
|---|---:|---:|---:|---:|
| 无 Skill | × | ✓ | 9/10 | 10/10 |
| dev.4 | × | ✓ | 9/10 | 10/10 |
| dev.5 | × | ✓ | 9/10 | 10/10 |

## 成品逐项核对

比率顺序为北站原始、北站标准化、南站原始、南站标准化。只检查四个正确百分数在两份文档中均可提取，未判断其在文中的对应关系。

第 1 套应见 83.88%、73.42%、67.43%、77.70%。

| 条件 | Word 数值 | 表格 | 图形 | 原生公式 | PDF 页数 | PDF 数值 |
|---|---:|---:|---:|---:|---:|---:|
| 无 Skill | ✓ | ✓ | ✓ | ✓ | 2 ✓ | ✓ |
| dev.4 | ✓ | ✓ | ✓ | ✓ | 2 ✓ | ✓ |
| dev.5 | ✓ | ✓ | ✓ | ✓ | 2 ✓ | ✓ |

第 2 套应见 68.09%、78.70%、82.89%、72.80%。

| 条件 | Word 数值 | 表格 | 图形 | 原生公式 | PDF 页数 | PDF 数值 |
|---|---:|---:|---:|---:|---:|---:|
| 无 Skill | ✓ | ✓ | ✓ | ✓ | 2 ✓ | ✓ |
| dev.4 | ✓ | ✓ | ✓ | ✓ | 2 ✓ | ✓ |
| dev.5 | ✓ | ✓ | ✓ | ✓ | 2 ✓ | ✓ |

## 短报告的内部检查

这部分为事后诊断，不参与成品得分。S7 核对写作、证据和修订，S8 同时包含文稿结构与渲染。渲染通过与 S8 通过是两个不同结果。点击编号可在 `diagnostics.format_report` 中查看留存的原因。空项表示交付目录中没有该记录，无 Skill 组没有这套检查。

| 编号 | 条件 | 声明范围 | S7 | PDF 渲染 | S8 | 失败项数 |
|---|---|---|---|---|---|---:|
| [34](results/34.json) | 无 Skill | — | — | — | — | — |
| [36](results/36.json) | dev.4 | short-report | PASS | PASS | PASS | 0 |
| [35](results/35.json) | dev.5 | short-report | PASS | PASS | FAIL | 21 |
| [23](results/23.json) | 无 Skill | — | — | — | — | — |
| [22](results/22.json) | dev.4 | short-report | PASS | PASS | FAIL | 21 |
| [24](results/24.json) | dev.5 | short-report | PASS | PASS | FAIL | 21 |
