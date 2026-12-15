"""Check a paired observations file and print a GitHub job summary."""
from __future__ import annotations

import argparse
from collections import Counter
import json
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


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('results', type=Path)
    parser.add_argument('--verify-checkout', action='store_true', help='Match runner and candidate ZIP SHA-256')
    args = parser.parse_args()
    print(summary(json.loads(args.results.read_text(encoding='utf-8')), verify_checkout=args.verify_checkout))
