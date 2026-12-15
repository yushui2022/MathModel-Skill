"""Compare installed Standard ZIPs using public CLI entry points, without a model."""
from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import os
import platform
import subprocess
import sys
import tempfile
import zipfile
from collections import Counter
from importlib.metadata import version
from pathlib import Path

import cases

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
BASE = '458eb99e293b1c4437ed5e894c691e251151fb3c'
ZIP = 'dist/MathModel-Skill-Standard.zip'
BASE_SHA = '826815948f6a927a284966acb80333a7d6797d3ea7d95f630214ab8970438e34'
ORCH = 'paper-workflow-orchestrator'
DATA = 'data-cleaning-and-visualization'
STEPS = {
    'preflight': (ORCH, 'preflight_check.py'),
    'analysis': ('problem-doc-model-selector', 'analyze_problem.py'),
    'route': ('modeling-paper-rubric-and-model-selector', 'build_model_route.py'),
    'loader': (DATA, 'robust_loader.py'),
    'clean': (DATA, 'clean_data.py'),
    'plan': (DATA, 'build_data_visualization_plan.py'),
    'code': ('model-code-and-result-generator', 'build_result_contracts.py'),
    'guard': (ORCH, 'workflow_guard.py'),
}
REPORTS = {'preflight': 'preflight_report.json', 'loader': 'data_cleaned/load_report.json',
           'clean': 'data_cleaned/cleaning_report.json'}


def digest(data):
    return hashlib.sha256(data).hexdigest()


def invoke(root, script, *args):
    return subprocess.run([sys.executable, str(script), *args], cwd=root,
                          capture_output=True, encoding='utf-8', errors='replace', timeout=90,
                          env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'})


class Project:
    def __init__(self, package, name, files):
        self.root = package.parent / name
        self.out = self.root / 'paper_output'
        inputs = self.root / 'problem_files'
        inputs.mkdir(parents=True)
        for filename, data in {**files, 'task.md': cases.STATEMENT}.items():
            (inputs / filename).write_bytes(data)
        result = invoke(self.root, package / 'install.py', '--project-root', str(self.root), '--platform', 'codex')
        if result.returncode:
            raise RuntimeError(result.stdout + result.stderr)
        self.skills = self.root / '.agents/skills'

    def read(self, name):
        return json.loads((self.out / name).read_text(encoding='utf-8'))

    def write(self, name, payload):
        (self.out / name).write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding='utf-8')

    def run(self, step):
        if step == 'runner':
            script = self.out / 'code/modeling/run_modeling.py'
        else:
            skill, filename = STEPS[step]
            script = self.skills / skill / 'scripts' / filename
        args = ['--status'] if step == 'guard' else []
        result = invoke(self.root, script, *args)
        if result.returncode == 0:
            return True
        # A crash, missing dependency or timeout must not earn credit for rejecting bad data.
        if result.returncode != 1 or step not in REPORTS or 'Traceback' in result.stderr:
            raise RuntimeError(f'{step}: {result.stdout}\n{result.stderr}')
        report = self.read(REPORTS[step])
        if report.get('status') != 'FAIL' or not report.get('errors') or report.get('deps', {}).get('missing'):
            raise RuntimeError(f'{step}: {result.stdout}\n{result.stderr}')
        return False

    def require(self, *steps):
        for step in steps:
            if not self.run(step):
                raise RuntimeError(f'Unexpected rejection during {step}: {self.read(REPORTS[step])["errors"]}')

    def next_step(self):
        self.require('guard')
        return self.read('qa/workflow_guard_report.json')['next_step']


def header_map(entries, field):
    result = {}
    for item in entries:
        for table in item.get('sheets', [item]):
            sheet = table.get('sheet', table.get('name'))
            result[(Path(item['path']).name, sheet)] = table.get(field, [])
    return result


def check_import(p, expected):
    for step in ('preflight', 'analysis', 'loader', 'clean'):
        if not p.run(step):
            return False, {'rejected_at': step}
    manifest = p.read('input_manifest.json')['entries']
    raw = [entry for entry in manifest if entry['usable_for_modeling']]
    headers = {(name, sheet): rows[0] for name, sheets in expected.items() for sheet, rows in sheets.items()}
    observed = {}
    for label, files, key in [
        ('preflight', raw, 'sample_cols'),
        ('analysis', p.read('step1/problem_analysis.json')['data_files'], 'columns'),
        ('loader', p.read(REPORTS['loader'])['data_files'], 'sample_cols'),
    ]:
        columns = header_map(files, key)
        if columns != headers:
            observed[label] = [{'file': name, 'sheet': sheet, 'columns': cols}
                               for (name, sheet), cols in columns.items()]
    tables = {}
    datasets = p.read(REPORTS['clean'])['datasets']
    for item in datasets:
        with (p.root / item['cleaned_output']).open(encoding='utf-8-sig', newline='') as handle:
            tables.setdefault(Path(item['path']).name, {})[item.get('sheet')] = list(csv.reader(handle))
    if tables != expected or len(datasets) != len(headers):
        observed['exports'] = tables
    return not observed, {'tables': len(datasets), 'rows': sum(len(t) - 1 for s in tables.values() for t in s.values()),
                          'mismatches': observed}


def check_rejection(p):
    for step in ('preflight', 'loader', 'clean'):
        if not p.run(step):
            report = p.read(REPORTS[step])
            message = report['errors'][0].replace(str(p.root), '').replace(p.root.as_posix(), '')
            return not report.get('datasets'), {'rejected_at': step, 'error': message}
    return False, {'accepted': True}


def check_route(p, mode):
    p.require('preflight', 'analysis', 'route', 'loader', 'clean')
    route = p.read('plan/model_route.json')
    expected = {}
    for qid, zone in [('Q1', '北区'), ('Q2', '南区')]:
        expected[qid] = (f'{zone}.xlsx', '读数') if mode == 'two-books' else ('zones.xlsx', zone)
    for question in route['questions']:
        qid = question['question_id']
        question.update(data_source='problem_files/' + expected[qid][0], task_type='预测/回归', regression=cases.REGRESSION)
        if mode != 'ambiguous':
            question['sheet'] = expected[qid][1]
    p.write('plan/model_route.json', route)
    p.require('plan')
    sources = {d['cleaned_output']: Path(d['path']).name + '#' + d['sheet']
               for d in p.read(REPORTS['clean'])['datasets']}
    figures = p.read('plan/visualization_plan.json')['figures']
    routes = {qid: sorted({sources.get(f.get('data_source'), 'unknown') if f.get('data_source') else 'unbound'
                           for f in figures if f['question_id'] == qid}) for qid in expected}
    if mode == 'ambiguous':
        return all(v == ['unbound'] for v in routes.values()), {'plot_sources': routes}
    p.require('code', 'runner')
    predictions = {}
    for qid in expected:
        rows = p.read(f'results/{qid.lower()}_baseline.json')['predictions']
        predictions[qid] = [round(row['predicted'], 8) for row in rows]
    correct = routes == {key: ['#'.join(value)] for key, value in expected.items()} and predictions == cases.ANSWERS
    return correct, {'plot_sources': routes, 'predictions': predictions}


def check_recovery(p, mode):
    if mode == 'no-manifest':
        return check_loader(p)
    p.require('preflight', 'analysis', 'route', 'loader', 'clean', 'plan')
    before = p.next_step()
    if before != 'S4':
        raise RuntimeError(f'Invalid recovery fixture, got {before}')
    if mode == 'resume':
        # Simulate an earlier run, without a sleep or filesystem time resolution assumptions.
        # Rebind by rerunning S1–S3 after setting a known past timestamp.
        manifest = p.read('input_manifest.json')
        manifest['generated_at'] = '2025-01-01T00:00:00'
        p.write('input_manifest.json', manifest)
        p.require('analysis', 'route', 'loader', 'clean', 'plan', 'preflight')
    elif mode == 'input-edited':
        (p.root / 'problem_files/flow.csv').write_bytes(cases.CSV + b'006,6,15\n')
    elif mode == 'missing-cleaning':
        (p.out / REPORTS['clean']).unlink()
    elif mode == 'unknown-load':
        report = p.read(REPORTS['loader'])
        report['status'] = 'UNKNOWN'
        p.write(REPORTS['loader'], report)
    elif mode == 'reimport':
        p.require('clean')
    else:
        raise ValueError(mode)
    expected = {'resume': 'S4', 'input-edited': 'S0'}.get(mode, 'S3')
    actual = p.next_step()
    return expected == actual, {'expected_next': expected, 'next': actual}


def check_loader(p):
    accepted = p.run('loader')
    report = p.read(REPORTS['loader'])
    scanned = report['summary']['file_count_scanned']
    return not accepted and scanned == 0, {'accepted': accepted, 'files_scanned': scanned}


def suite(data, valid, unsafe, routes):
    results = []

    def test(group, name, files, check, *args):
        ok, observation = check(Project(package, name, files), *args)
        results.append({'id': name, 'group': group, 'pass': ok, 'observed': observation})
        print('  ', 'PASS' if ok else 'MISS', name, '' if ok else observation, flush=True)

    with tempfile.TemporaryDirectory(prefix='mathmodel-ab-') as work:
        package = Path(work).resolve() / 'bundle'
        with zipfile.ZipFile(io.BytesIO(data)) as archive:
            archive.extractall(package)
        release = (package / 'VERSION').read_text(encoding='utf-8').strip()
        print(release, digest(data), flush=True)
        for name, inputs, expected in valid:
            test('import', name, inputs, check_import, expected)
        for name, filename, content in unsafe:
            test('reject', name, {filename: content}, check_rejection)
        for mode, inputs in routes.items():
            test('route', mode, inputs, check_route, mode)
        for mode in ('no-manifest', 'resume', 'input-edited', 'missing-cleaning', 'unknown-load', 'reimport'):
            test('recovery', mode, {'flow.csv': cases.CSV}, check_recovery, mode)
    passed = sum(row['pass'] for row in results)
    print(f'{passed}/{len(results)}', flush=True)
    return {'version': release, 'zip_sha256': digest(data), 'passed': passed, 'total': len(results), 'cases': results}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--compare', action='store_true', help='Also run the pinned dev.4 ZIP from Git history')
    parser.add_argument('--baseline-zip', type=Path, help='Use a local copy of the same pinned ZIP (shallow clones)')
    parser.add_argument('--json', type=Path, help='Write observations to this JSON file')
    args = parser.parse_args()
    inputs = list(cases.valid_tables()), list(cases.unsafe_tables()), cases.route_inputs()
    report = {'schema': 1, 'python': platform.python_version(), 'os': platform.system(),
              'dependencies': {n: version(n) for n in ['openpyxl', 'numpy', 'pandas']},
              'scripts': {f: digest((HERE / f).read_bytes()) for f in ['cases.py', 'run.py']}}
    if args.compare or args.baseline_zip:
        data = args.baseline_zip.read_bytes() if args.baseline_zip else subprocess.check_output(
            ['git', 'show', f'{BASE}:{ZIP}'], cwd=REPO)
        if digest(data) != BASE_SHA:
            parser.error('The baseline ZIP does not match the pinned SHA-256')
        report['baseline_commit'] = BASE
        report['baseline'] = suite(data, *inputs)
    current = report['current'] = suite((REPO / ZIP).read_bytes(), *inputs)
    if 'baseline' in report:
        pairs = zip(report['baseline']['cases'], current['cases'], strict=True)
        transitions = Counter()
        for a, b in pairs:
            if a['id'] != b['id']:
                raise RuntimeError('Unpaired results')
            transitions[{(False, True): 'fixed', (True, False): 'regressed',
                         (True, True): 'both_pass', (False, False): 'both_miss'}[a['pass'], b['pass']]] += 1
        report['pairs'] = {k: transitions[k] for k in ('fixed', 'regressed', 'both_pass', 'both_miss')}
        print(report['pairs'])
    if args.json:
        args.json.write_text(json.dumps(report, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
    return int(current['passed'] != current['total'])


if __name__ == '__main__':
    raise SystemExit(main())
