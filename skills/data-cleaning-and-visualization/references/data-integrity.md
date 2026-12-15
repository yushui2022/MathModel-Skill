# 数据导入与统计预处理

在通用导入器报错，或需要填补、去重、类型转换时阅读。通用脚本只负责保真导入，不替赛题决定数据含义。

## 通用导入器的边界

- 先预检，再运行 `clean_data.py` 或 `run_pipeline.py`；两者支持 `--project-root`。
- 仅消费当前 manifest 批准的原始数据。新爬取的数据也须重新登记、分类和校验哈希。
- CSV/TSV 保留文本编号、空值和重复行；异常字段数直接报错。另有可读题面时，预检可识别带唯一表头、至少两行等宽记录、首列以外有稳定数值列的制表符 TXT。按原件核对字段与用途。其余 TXT 默认作题面，若实为数据表，保留原件并生成可审核的 CSV/TSV 副本后重新预检。
- XLSX 每个工作表单独导出，空表记录跳过理由。首行必须是明确且唯一的字段名。
- 公式、合并单元格、多层表头、JSON 嵌套结构需专用读取脚本；不能把诊断 PASS 当成正确解释数据。
- Excel 导出保留单元格值，不保留展示格式。日期、百分比、数值格式显示的前导零及单位仍需核对原表。
- 每次导入使用独立运行目录。下游从当前 `cleaning_report.json.datasets[].cleaned_output` 取路径，不猜测文件名，不递归捡取旧 CSV。
- 清单、原始数据或导出文件变化后，重新导入并更新计划。旧文件保留供排查，不作为本轮结果。

## 赛题代码应明确的事项

在 `data_plan.json` 或赛题处理记录中按使用到的数据记录工作表、表头位置、字段含义、单位、标识列及空值含义。不必引入额外用户检查点；无法从题面和附件确定且影响结论时才询问。

每项实际变更记录原因、受影响行数或单元格数、变更前后统计及对应代码路径。不得默认认为重复记录是错误，也不能把缺测、零值和不适用混为一类。

预测题先确定时间/分组切分，再在训练集内拟合填补、标准化、编码和特征选择。交叉验证中每个训练折单独拟合；验证集和测试集只应用已拟合变换。不得先对全量数据填均值再划分训练测试集。

清洗报告的 `LOSS_PRESERVING_IMPORT_ONLY` 不是模型正确性或论文质量认证。自定义预处理代码及其输入、输出仍需纳入 S4-S6 的真实运行与证据审计。

## 专用读取脚本的交接

通用导入失败后，专用脚本应真实读取并验证数据，再生成兼容的 `cleaning_report.json`，不能手工把旧报告改成 PASS。报告包含 `schema_version`、UTC `generated_at`、`generated_by`、`status`、`input_hashes`、`datasets`、`skipped_files` 和 `errors`。`input_hashes` 绑定当前 input manifest、使用的原始文件及专用脚本；每个 dataset 至少记录 `path`、`sheet`、`source_sha256`、`cleaned_output`、`output_sha256`、`rows_before`、`rows_after`、`columns`、`transformations` 和 `semantic_validation`。

每个实际修改写入 `transformations`，包含原因和影响范围。复杂源表里的文字说明仍应保留在原附件中并在题意分析中引用；导出值、表头和单位要与原表抽样对照。重新生成数据/图表计划后才能进入建模，不沿用失败前的计划或猜测输出路径。

## 逐问选表与关联

在 `problem_analysis.json` 的对应问题记录选表信息，S2 会把它复制到 `model_route.json`。也可以在 S2 的 `questions[]` 中补上。以下为一个库存核对示例。

```json
{
  "question_id": "Q2",
  "data_source": "problem_files/台账.xlsx",
  "sheet": "出库明细",
  "required_fields": ["物料编码", "出库量"],
  "additional_sources": [
    {"data_source": "problem_files/单价.tsv", "required_fields": ["物料编码", "含税单价"]}
  ]
}
```

`data_source` 是原文件路径。只有一个候选表时可省略选择。工作簿有多个可用表时填写 `sheet`，不同文件有同名表时同时提供路径。字段名需与导出列完全一致。无表格输入的理论题可用 `no_table_reason` 说明原因，不要同时声明来源。

S3 将每问的主表和辅助表写入 `data_plan.json` 的 `question_links[].inputs`。每项含原始 `path`、`sheet`、`required_fields` 与当前 `cleaned_output`。图表计划的 `data_source` 指向主表本次导出的 CSV，`inputs` 保留所有来源。非唯一匹配显示 `needs_binding`，要修正路线再运行 `build_data_visualization_plan.py`，无需重复清洗。

多表连接由赛题代码完成。先对照单位和主键，检查空键、重复键、未匹配行和关联前后记录数。例中每个物料应只对应一个有效单价，可用 `merge(..., validate="many_to_one", indicator=True)` 验证，并单独检查未匹配的编码。如果价格随时间变动，必须先定义生效区间，再按时点匹配。不得在连接后任意去重。将连接规则和核对结果留在赛题项目中。

## 容易读错的显示值

- 分隔文本支持 UTF-8（可带 BOM）、GB18030 和带 BOM 的 UTF-16。TSV 固定按制表符读取，CSV 按引号外的逗号、分号或制表符判断，单列不会被任意字母拆开。遇到歧义或 NUL 时核对原始编码与分隔符。
- XLSX 示例中，数字 7 用 `000` 格式显示为 007，0.15 用百分比格式显示为 15%。脚本保留存储值，在 `parsing.display_hints` 记录常见格式、示例坐标和数量。按题意恢复编号或换算单位，避免重复乘 100。提示不覆盖所有自定义格式。旧 XLS 的缓存公式须对照原件专门复核。
- Excel 错误单元格、XLSX 公式和合并单元格需要专用读取。确认文本 `NA`、Excel 错误值、零和空白的含义。工作表隐藏、空表或样本量极少时看原表说明，不能根据文件顺序选用。
- 图表预览优先使用声明的主表字段。二元数值关系用实际数值坐标，缺失的观测对单独计数。字段选择仍需核对题意，不能据此推断因果。
- `run_pipeline.py --plan-only` 仅跳过绘图。正式实验图仍需真实计算。单独运行 `robust_loader.py --input-dir` 只打印预览，不覆盖正式报告。
