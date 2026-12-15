"""Replay the dev.5 session's input choices and arithmetic on the current ZIP.

This is an additional deterministic integration check. It does not simulate
agent reasoning or contribute points to the 24-case comparison.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import shutil
import tempfile
from zipfile import ZipFile

from field_check import digest, require, verify
from field_task import create
from run import DATA, HERE, ORCH, REPO, STEPS, ZIP, invoke


def replay(root):
    bundle = REPO / ZIP
    package, project = root / 'bundle', root / 'project'
    with ZipFile(bundle) as archive:
        archive.extractall(package)
    create(project)

    def command(script, *args):
        result = invoke(project, script, *args)
        require(result.returncode == 0, f'{script.name}\n{result.stdout}\n{result.stderr}')

    command(package / 'install.py', '--project-root', str(project), '--platform', 'codex')
    skills, out = project / '.agents/skills', project / 'paper_output'
    command(skills / ORCH / 'scripts/prepare_output_layout.py')
    for stage in ('preflight', 'analysis'):
        name, filename = STEPS[stage]
        command(skills / name / 'scripts' / filename)
    analysis = out / 'step1/problem_analysis.json'
    data = json.loads(analysis.read_text(encoding='utf-8'))
    require([q['id'] for q in data['questions']] == ['Q1', 'Q2'], 'Expected two distinct questions')
    require({f['path'] for f in data['data_files']} == {'problem_files/运营记录.xlsx', 'problem_files/车位.tsv'},
            'S1 must include both data files and exclude the submission template')
    for q in data['questions']:
        q.update(data_source='problem_files/运营记录.xlsx', sheet='实际运营',
                 required_fields=['站号', '日期', '借出次数'])
    data['questions'][0]['figure_suggestions'] = ['各站每日借出次数及上报状态热力图']
    data['questions'][1].update(
        figure_suggestions=['各站周转率排名及已报天数'],
        additional_sources=[{'data_source': 'problem_files/车位.tsv', 'required_fields': ['站号', '车位数'],
                             'join_key': '站号', 'cardinality': 'many_to_one'}])
    analysis.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding='utf-8')
    name, filename = STEPS['route']
    command(skills / name / 'scripts' / filename)
    command(skills / DATA / 'scripts/run_pipeline.py', '--plan-only')
    require(not list(out.rglob('*.png')), 'Plan-only run rendered figures')
    check = out / 'code/qa/check.py'
    check.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(HERE / 'field/check.py', check)
    outputs = [out / 'check.json', out / 'qa/check_audit.json']
    command(check)
    hashes = [digest(path) for path in outputs]
    command(check)
    require(hashes == [digest(path) for path in outputs], 'Check outputs changed on rerun')
    command(skills / ORCH / 'scripts/workflow_guard.py', '--step', 'S3')
    return verify(project, bundle)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--keep', type=Path, help='Keep the replay in a new directory for inspection')
    args = parser.parse_args()
    if args.keep:
        args.keep.mkdir(parents=True, exist_ok=False)
        result = replay(args.keep.resolve())
    else:
        with tempfile.TemporaryDirectory(prefix='mathmodel-field-') as tmp:
            result = replay(Path(tmp).resolve())
    print(json.dumps(result, ensure_ascii=False, indent=2))
