"""Check a paired observations file and print a GitHub job summary."""
from __future__ import annotations

import argparse
from collections import Counter
from html import escape
import json
import sys
from string import Template
from pathlib import Path

from run import BASE, BASE_SHA, HERE, REPO, ZIP, digest

GROUPS = {'import': ('导入全流程', 10), 'reject': ('异常拦截', 5),
          'route': ('逐问选表', 3), 'recovery': ('中断恢复', 6)}


def checked_rows(arm):
    cases = arm['cases']
    if (Counter(c['group'] for c in cases) != Counter({k: n for k, (_, n) in GROUPS.items()})
            or len({c['id'] for c in cases}) != len(cases)
            or any(type(c['pass']) is not bool or not isinstance(c['observed'], dict) for c in cases)
            or arm['total'] != len(cases) or arm['passed'] != sum(c['pass'] for c in cases)):
        raise ValueError('Invalid case groups, observations or totals')
    return cases


def summary(report, *, verify_checkout=False):
    old, new = report['baseline'], report['current']
    if report['schema'] != 1 or report['baseline_commit'] != BASE or old['zip_sha256'] != BASE_SHA:
        raise ValueError('Expected a v1 comparison against the pinned baseline')
    if verify_checkout:
        scripts = {f: digest((HERE / f).read_bytes()) for f in ('cases.py', 'run.py')}
        if scripts != report['scripts'] or digest((REPO / ZIP).read_bytes()) != new['zip_sha256']:
            raise ValueError('Runner or current ZIP differs from this checkout')
    left, right = checked_rows(old), checked_rows(new)
    transitions = Counter()
    for a, b in zip(left, right, strict=True):
        if (a['id'], a['group']) != (b['id'], b['group']):
            raise ValueError('Unpaired case IDs or groups')
        transitions[a['pass'], b['pass']] += 1
    pairs = dict(fixed=transitions[False, True], regressed=transitions[True, False],
                 both_pass=transitions[True, True], both_miss=transitions[False, False])
    if pairs != report['pairs']:
        raise ValueError('Transition counts disagree with the observations')

    lines = ['## 附件处理对照基准 v1', '',
             f"| 场景 | {old['version']} | {new['version']} |", '| --- | ---: | ---: |']
    for group, (label, size) in GROUPS.items():
        counts = [sum(c['pass'] for c in arm if c['group'] == group) for arm in (left, right)]
        lines.append(f'| {label} | {counts[0]}/{size} | {counts[1]}/{size} |')
    lines += [f"| **合计** | **{old['passed']}/{old['total']}** | **{new['passed']}/{new['total']}** |", '',
              f"新增通过 {pairs['fixed']} 项，两版通过 {pairs['both_pass']} 项，"
              f"退步 {pairs['regressed']} 项，两版未通过 {pairs['both_miss']} 项。", '',
              '同批输入、独立安装的脚本回归检查。每个场景的全部要求都满足才得分。'
              '结果仅适用于这组公开用例，不衡量论文质量或模型通用能力。', '',
              f"当前通用包 SHA-256 为 `{new['zip_sha256']}`。"]
    missed = [c['id'] for c in right if not c['pass']]
    if missed:
        lines += ['', '当前未通过的场景包括 ' + ', '.join(missed)]
    return '\n'.join(lines)


LABELS = {
    'csv-ordinary': '普通 CSV', 'xlsx-ordinary': '双表工作簿', 'csv-quoted': '跨行引号、空值、重复记录',
    'csv-one-column': '单列表头', 'csv-quoted-header': '带引号的组合表头', 'csv-gb18030': 'GB18030 与分号',
    'tsv-utf8': 'UTF-8 制表符', 'csv-utf16-bom': '带 BOM 的 UTF-16', 'xlsx-six-sheets': '六张工作表',
    'templates': '提交模板与原始数据混放', 'ragged': '数据行列数异常', 'duplicate-header': '表头重名',
    'nul-byte': '内嵌 NUL 字符', 'formula': '未经核验的公式', 'excel-error': 'Excel 错误单元格',
    'explicit': '同一工作簿的南北两区', 'two-books': '两个工作簿的同名工作表', 'ambiguous': '未指定工作表',
    'no-manifest': '缺少输入清单', 'resume': '重复预检相同输入', 'input-edited': '原始数据改动',
    'missing-cleaning': '清洗报告被移除', 'unknown-load': '未知诊断状态', 'reimport': '重新导入相同文件',
}


def html_report(report):
    """Static, self-contained details with no scripts, remote assets or live queries."""
    old, new = report['baseline'], report['current']
    versions = [escape(arm['version']) for arm in (old, new)]
    chart, details = [], []
    for group, (label, size) in GROUPS.items():
        chart.append(f'<div class="row"><b>{label}</b><div class="pair">')
        details.append(f'<h2>{label}</h2>')
        for arm, style, version in zip((old, new), ('old', 'new'), versions, strict=True):
            count = sum(c['pass'] for c in arm['cases'] if c['group'] == group)
            chart.append(f'<div class="track {style}" aria-hidden="true"><i style="width:{100*count/size:.2f}%"></i>'
                         f'</div><span aria-label="{version} {count}/{size}">{count}/{size}</span>')
        chart.append('</div></div>')
        for a, b in zip(old['cases'], new['cases'], strict=True):
            if a['group'] != group:
                continue
            name = a['id']
            details.append(f'<details><summary><span>{escape(LABELS.get(name, group))}'
                           f'<small>{escape(name)}</small></span>')
            for case in (a, b):
                details.append('<em class="pass">✓ 通过</em>' if case['pass'] else '<em class="miss">未通过</em>')
            details.append('</summary><div class="observations">')
            for case, version in zip((a, b), versions, strict=True):
                data = escape(json.dumps(case['observed'], ensure_ascii=False, indent=2))
                details.append(f'<div><b>{version}</b><pre>{data}</pre></div>')
            details.append('</div></details>')

    def exports(arm):
        return sum('mismatches' in r['observed'] and 'exports' not in r['observed']['mismatches']
                   for r in arm['cases'] if r['group'] == 'import')

    environment = [report['os'], 'Python ' + report['python']]
    environment.extend(f'{name} {v}' for name, v in report['dependencies'].items())
    template = Template((HERE / 'report.html').read_text(encoding='utf-8'))
    return template.substitute(
        baseline=versions[0], candidate=versions[1], before=old['passed'], after=new['passed'], size=old['total'],
        old_exports=exports(old), new_exports=exports(new), old_hash=escape(old['zip_sha256']),
        new_hash=escape(new['zip_sha256']), environment=escape(' · '.join(environment)), **report['pairs'],
        chart=''.join(chart), observations=''.join(details))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('--verify-checkout', action='store_true', help='Match runner and candidate ZIP SHA-256')
    parser.add_argument('--html', type=Path, help='Also generate a standalone offline comparison')
    args = parser.parse_args()
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    comparison = json.loads(args.results.read_text(encoding='utf-8'))
    print(summary(comparison, verify_checkout=args.verify_checkout))
    if args.html:
        args.html.write_text(html_report(comparison), encoding='utf-8')
