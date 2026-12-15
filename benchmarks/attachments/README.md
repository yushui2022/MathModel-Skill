# 附件处理对照基准

**同一批 24 个公开场景，Standard dev.4 通过 7 项，dev.5 通过 24 项。** 新增通过 17 项，两版均通过 7 项，未发现通过项退步。这里的“通过”要求一个场景内所有检查同时成立。

[逐项观察 JSON](results/dev4-vs-dev5.json) · [评分规则](PROTOCOL.md) · [输入与答案](cases.py) · [执行器](run.py) · [持续集成](https://github.com/yushui2022/MathModel-Skill/actions/workflows/ci.yml)

| 场景 | 2.4.0-dev.4 | 2.4.0-dev.5 | 核查内容 |
| --- | ---: | ---: | --- |
| 导入全流程 | 3/10 | 10/10 | 清单、审题、加载诊断的表名与表头，以及全部导出行和值 |
| 异常拦截 | 3/5 | 5/5 | 异常行宽、重名表头、NUL、公式、Excel 错误值 |
| 逐问选表 | 0/3 | 3/3 | 逐问图表来源、真实运行的留出预测、歧义时是否停止猜测 |
| 中断恢复 | 1/6 | 6/6 | 缺清单、重复预检、原件变化、缺报告、未知状态、重新导入 |
| **合计** | **7/24** | **24/24** | **同一用例只得一分** |

## 怎样理解这个结果

这些用例围绕[附件读取反馈](https://github.com/yushui2022/MathModel-Skill/issues/2)涉及的风险设计，使用原创合成数据。没有取得反馈者的原始赛题，无法判断其具体失误。开发时可见全部测试，样本也有共性。分数仅描述这一组回归检查，不代表真实赛题的成功率、各模型的优劣、论文质量或获奖概率。

- **导入**。只看最后产出的表格，旧版已有 8/10 与答案一致，新版为 10/10。旧版在 `csv-one-column` 中最终 CSV 正确，但预检和加载把 `value` 拆成 `Unnamed: 0` 与 `alue`。在 `xlsx-six-sheets` 中，六张表都导出了，审题只看到前五张。这些都按全流程失败计。
- **来源**。在 `explicit` 中，两版对北区、南区的预测都为 `[11, 13]`、`[6, 5]`。旧版 Q2 的图表计划却引用北区，修复后指向南区。`two-books` 检查同名工作表的文件来源。`ambiguous` 要求保留待选状态，禁止静默取第一张表。两版都收到相同的人工建模配置。
- **恢复**。`resume` 用固定的过去时间模拟已有清单。旧版重做预检会让已完成的计划失效。`reimport` 则相反，导出批次已变，旧版仍指向建模。新版区分两种情况，分别从 S4 继续和回到 S3。
- **拦截**。按协议，异常输入须以受控失败退出，报告保留原因且没有可交付的数据集。崩溃、超时、缺依赖会中止评测。有效输入仍可能需要人工核对单位、编码、特殊表头和公式缓存。

## 复现两版对照

从仓库根目录运行，使用 Python 3.11 或 3.12。建议先建独立虚拟环境。安装完依赖后，评测在本机运行，无需模型、密钥、联网或 LibreOffice。每个场景都在临时空项目安装通用 ZIP，通过命令行运行包内脚本，再独立读取产物评分。

```bash
python -m pip install -r requirements.txt
python scripts/build_release_packages.py --verify
python benchmarks/attachments/run.py --compare --json comparison.json
python benchmarks/attachments/report.py comparison.json --verify-checkout --html comparison.html
```

- 默认从 Git 历史读取固定基线。浅克隆或源码压缩包可以下载[旧版通用 ZIP](https://github.com/yushui2022/MathModel-Skill/raw/458eb99e293b1c4437ed5e894c691e251151fb3c/dist/MathModel-Skill-Standard.zip)，另存为 `dev4.zip`，执行 `python benchmarks/attachments/run.py --baseline-zip dev4.zip --json comparison.json`。校验值不一致会停止。
- 只测当前包时执行 `python benchmarks/attachments/run.py`。它直接使用 `dist/` 中的归档。开发时如改动了打包内容，先用 `python scripts/build_release_packages.py` 重建。当前包任一场景失败会返回非零退出码。
- `report.py` 重算分组、配对和总数。`--verify-checkout` 还会核对当前脚本与 ZIP 的 SHA-256。单独汇总历史记录时省去这个选项。要验证实际行为，请重新执行 `run.py`。
- CI 的 **Installed ZIP attachment benchmark** 会展示当次汇总，并将 `comparison.json` 和可离线展开查看的 `comparison.html` 保存为 `attachment-benchmark` 构件，保留 30 天。历史结果由仓库中的 [results/](results/) 长期保存。后续版本请新增记录，避免覆盖这次观察。

如只需查阅已发布的记录，在仓库根目录运行以下命令，再用浏览器打开生成的 `comparison.html`。报告无需安装前端依赖，所有观察记录都来自同一份 JSON。

```bash
python benchmarks/attachments/report.py benchmarks/attachments/results/dev4-vs-dev5.json --html comparison.html
```

另有 [13 项扩展回归](../../tests/test_attachment_handoff.py)。其中一项遍历 312 种有效的编码、分隔符与表头组合。它们不并入固定的 24 项。运行 `python tests/test_attachment_handoff.py` 可单独检查。

### 本次运行记录

2026-12-15 在 macOS 上使用 Python 3.12.16、openpyxl 3.1.5、NumPy 2.5.5、pandas 3.1.2。两版使用同一解释器、同一批文件字节。XLSX 内部时间戳可能随独立运行改变，判定按表格内容和行为进行。[协议与执行器提交](https://github.com/yushui2022/MathModel-Skill/commit/be0e4f31a03cb9732e9d3d8902717eb8cc950738) 早于实现改动，脚本哈希写入原始记录。

| 通用包 | 代码快照 | ZIP SHA-256 |
| --- | --- | --- |
| dev.4 | [458eb99](https://github.com/yushui2022/MathModel-Skill/tree/458eb99e293b1c4437ed5e894c691e251151fb3c) | `826815948f6a927a284966acb80333a7d6797d3ea7d95f630214ab8970438e34` |
| dev.5 | [a19247d](https://github.com/yushui2022/MathModel-Skill/tree/a19247d6a36351ca95ab18ffdeb91d5bad27920e) | `3830ef6cd3a6b3451f85e6ba96ac6d344d90935650bb19404e30bee04af94ffd` |

## 单车题实测

另用两个独立的 Codex 会话，各安装一个版本，给出同一[题面与提示词](field_task.py)和逐字节相同的附件。只做到 S3，允许会话查看原件并自行修正中间产物。任务同时包含测试表、实际运营表、乱序 GB18030 车位表和不应参与计算的提交模板。

**两版最终计算均正确。** 分别重跑会话给出的核对脚本，结果与各自第一次输出逐字节一致。两版都通过了各自的 S3 检查。这里观察到的差异在于如何得到可追溯的计划。

| 会话 | 逐问计划如何得到 | 数值与来源记录 |
| --- | --- | --- |
| dev.4 | 会话发现审题漏掉车位表且带入结果模板，纠正审题、路线，并编写 `prepare_plan.py` 重建数据与图表计划 | [旧版记录](results/field-dev4.json) |
| dev.5 | 会话按题意指定主表、辅助表和连接键，内置 `build_data_visualization_plan.py` 生成两份计划 | [新版记录](results/field-dev5.json) |

| 站号 | 已报借出次数 | 已报天数 | 车位数 | 次/车位/日 |
| --- | ---: | ---: | ---: | ---: |
| `001` | 30 | 3 | 10 | 1.0 |
| `010` | 48 | 2 | 15 | **1.6** |
| `100` | 120 | 3 | 40 | 1.0 |

题面仅给出 5 月 1–3 日。零次算上报，空白不计。合计 198 次、8 条记录，`010` 按 48 ÷ 2 ÷ 15 得 1.6，排名第一。Q1 使用运营记录中的“实际运营”表，Q2 还需按三位站号连接车位表。没有把这三天外推到整周。

两个会话各一次，没有固定采样种子或全部宿主参数。结果不计入 24 项，也不能推断平均节省时间、Token 或模型胜率。新版会话使用[首次构建 830ba50](https://github.com/yushui2022/MathModel-Skill/tree/830ba50407ec9fbf1800af431abe4fdc5b9f12fb)。随后修复了[预览图兼容性](https://github.com/yushui2022/MathModel-Skill/commit/1698e115a00eb396dcb34ce2514846c3f8cac434)和 [Windows 输出、引号内分隔符及 Excel 补零编号](https://github.com/yushui2022/MathModel-Skill/commit/a19247d6a36351ca95ab18ffdeb91d5bad27920e)。历史会话记录保留原包哈希。上面的 24 项对照和下面的重放都使用修订包，重放得到相同的数值和逐问来源。

### 不调用模型，重放新版的选择与计算

```bash
python benchmarks/attachments/replay_field.py --keep bicycle-demo
```

这个命令要求 `bicycle-demo` 尚不存在。它安装当前通用包，生成题面和原件，写入已知的逐问选表与字段选择，执行 S0–S3，再运行两次[新版会话实际编写的核对脚本](field/check.py)。打开 `bicycle-demo/project/paper_output/qa/check_audit.json` 可查看缺报位置、零值、关联行数和分站计算明细。不加 `--keep` 则使用临时目录。该命令重放已知选择，不测试模型能否独立找到答案。

### 用新会话试做

1. 运行 `python benchmarks/attachments/field_task.py my-trial`。在生成的项目内按[安装指南](../../docs/agent-install-guide.md)安装一个通用包，选择 Codex 的 `.agents/skills` 目录。
2. 只把命令输出的提示词、项目路径、已装 Skill 入口和 Python 环境交给新会话。不要提供答案、评测脚本或对照组记录。做对照时复制同一份 `problem_files/` 到另一个空项目，单独安装另一版。
3. 核对并重跑会话提供的复算命令，再从赛题根目录执行 `python .agents/skills/paper-workflow-orchestrator/scripts/workflow_guard.py --step S3`。
4. 在仓库根目录执行 `python benchmarks/attachments/field_check.py my-trial dist/MathModel-Skill-Standard.zip`，第二个参数须为该会话实际安装的包。检查器只读文件，不执行会话代码。它支持本次两种计划结构（`inputs` 或 `sources`），自定义结构需另行人工复核。还应阅读复算代码，确认结果确实来自原件和本次导出。
