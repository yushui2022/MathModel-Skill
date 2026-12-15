"""Check an independent Codex field run without importing or executing its code."""
from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
from zipfile import ZipFile

OPS = ('problem_files/运营记录.xlsx', '实际运营')
CAP = ('problem_files/车位.tsv', None)
COLUMNS = {OPS: ['站号', '日期', '借出次数'], CAP: ['站号', '车位数']}
SOURCES = {'Q1': [OPS], 'Q2': [OPS, CAP]}
# Arithmetic from field_task.py, independent of the Skill and submitted checks.
EXPECTED = {'total': 30 + 48 + 120, 'reported': 3 + 2 + 3,
            'rates': {'001': 30 / 3 / 10, '010': 48 / 2 / 15, '100': 120 / 3 / 40}, 'winner': '010'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def verify(project, bundle):
    root = project.resolve()
    out = root / 'paper_output'

    def read(name):
        return json.loads((out / name).read_text(encoding='utf-8'))

    with ZipFile(bundle) as archive:
        version = archive.read('VERSION').decode().strip()
        for name in archive.namelist():
            if name.startswith('skills/') and not name.endswith('/'):
                require((root / '.agents' / name).read_bytes() == archive.read(name), f'Skill differs: {name}')
    guard = read('qa/workflow_guard_report.json')
    require(guard.get('target_step') == 'S3' and guard['status'] == 'PASS'
            and [s['step'] for s in guard['steps'] if s['status'] == 'PASS'] == ['S0', 'S1', 'S2', 'S3'],
            'Run workflow_guard.py --step S3 and address any failures first')
    answer = read('check.json')
    require(answer == EXPECTED and all(type(n) in (float, int) for n in answer['rates'].values()),
            'Check site IDs, denominator, zero counts, missing records and winner')
    report = read('data_cleaned/cleaning_report.json')
    require(report['status'] == 'PASS', 'Import failed')
    exports = {}
    for record in report['datasets']:
        key = (record['path'], record.get('sheet'))
        if key in COLUMNS:
            target = (root / record['cleaned_output']).resolve()
            require(target.is_relative_to(out / 'data_cleaned') and key not in exports
                    and record['source_sha256'] == digest(root / key[0])
                    and record['output_sha256'] == digest(target), 'Missing, duplicate or stale export')
            exports[key] = record['cleaned_output']

    def check_link(row):
        qid = row['question_id']
        # dev.4's independent session supplied a custom plan with a "sources" list.
        links = row.get('inputs', row.get('sources', []))
        require([(v['path'], v.get('sheet')) for v in links] == SOURCES[qid], f'{qid} input mismatch')
        for item, key in zip(links, SOURCES[qid], strict=True):
            require(item['cleaned_output'] == exports[key] and
                    set(item.get('required_fields', item.get('fields', []))) == set(COLUMNS[key]),
                    f'{qid} wrong exported file or fields')

    plan = read('plan/data_plan.json')
    plots = read('plan/visualization_plan.json')
    require(sorted(q['question_id'] for q in plan['question_links']) == sorted(SOURCES), 'Missing data plan')
    require({f['question_id'] for f in plots['figures']} == set(SOURCES), 'Missing chart plan')
    for row in plan['question_links']:
        check_link(row)
    for figure in plots['figures']:
        check_link(figure)
        require(figure['data_source'] == exports[OPS], 'Chart is not tied to operational records')

    raw = {p.name: digest(p) for p in sorted((root / 'problem_files').iterdir()) if p.is_file()}
    scripts = {p.relative_to(out).as_posix(): digest(p) for p in sorted((out / 'code').rglob('*.py'))}
    require(scripts, 'No task-specific Python code available for review')
    return {'version': version, 'zip_sha256': digest(bundle), 'input_sha256': raw,
            'guard': 'S0–S3 PASS', 'answer': answer, 'check_sha256': digest(out / 'check.json'),
            'data_plan_by': plan.get('generated_by'), 'chart_plan_by': plots.get('generated_by'),
            'verified_plan_sources': {q: [{'path': k[0], 'sheet': k[1], 'fields': COLUMNS[k]} for k in keys]
                                      for q, keys in SOURCES.items()},
            'task_script_sha256': scripts}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('project', type=Path)
    parser.add_argument('bundle', type=Path, help='Exact Standard ZIP used for installation')
    parser.add_argument('--json', type=Path)
    args = parser.parse_args()
    text = json.dumps(verify(args.project, args.bundle), ensure_ascii=False, indent=2)
    if args.json:
        args.json.write_text(text + '\n', encoding='utf-8')
    print(text)
