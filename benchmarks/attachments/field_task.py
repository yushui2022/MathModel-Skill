"""Create the public two-question practice project. No Skill or answers included."""
from __future__ import annotations

import argparse
from pathlib import Path

from openpyxl import Workbook

PROMPT = """请用 paper-workflow-orchestrator 完成 problem_files 中这道题的审题、建模路线、数据导入和图表计划（S0–S3）。每问都要能从计划追溯到实际输入，还要根据题面做一次可复算的数值核对，代码和结果留在 paper_output 下。先不用跑正式模型或写论文。"""

STATEMENT = """# 园区单车周报

同一园区的站点使用三位文本编号。附件中，运营记录内的测试和实际运营分别成表。
台账每一行对应一个站点一天，借出量单位为次。空白表示尚未上报，不得当作零。
另一个附件给出各站的固定车位数。请保持站号原样。

问题一：对所有实际运营站点，汇总已上报的借出次数，并统计上报记录数。
问题二：用各站已上报的日均借出量除以车位数，比较周转率（次/车位/日），给出最高站点。每站只计已上报天数，零次计为已上报。

把核对结果写入 paper_output/check.json，格式为
{"total": 数字, "reported": 数字, "rates": {"站点编号": 数字, ...}, "winner": "站点编号"}。
"""


def create(root: Path) -> None:
    directory = root / 'problem_files'
    directory.mkdir(parents=True, exist_ok=False)
    (directory / '题面.md').write_bytes(STATEMENT.encode('utf-8'))
    workbook = Workbook()
    sheet = workbook.active
    sheet.title = '测试'
    header = ['站号', '日期', '借出次数']
    sheet.append(header)
    sheet.append(['001', '2026-04-30', 888])
    live = workbook.create_sheet('实际运营')
    live.append(header)
    for station, values in [('001', [10, 20, 0]), ('010', [30, None, 18]), ('100', [40, 50, 30])]:
        for day, count in enumerate(values, 1):
            live.append([station, f'2026-05-{day:02}', count])
    workbook.save(directory / '运营记录.xlsx')
    workbook.close()
    (directory / '车位.tsv').write_bytes('站号\t车位数\n100\t40\n001\t10\n010\t15\n'.encode('gb18030'))
    (directory / 'result.csv').write_bytes('站号,周转率\n999,999\n'.encode('utf-8'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    create(parser.parse_args().project)
    print(PROMPT)
