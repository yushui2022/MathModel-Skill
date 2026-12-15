"""Regressions beyond the fixed A/B cases: actual multi-table handoff and invalidation."""
from __future__ import annotations

import csv
import json
from itertools import product
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from openpyxl import Workbook

SKILLS = Path(__file__).resolve().parents[1] / 'skills'
ORCH = SKILLS / 'paper-workflow-orchestrator/scripts'
DATA = SKILLS / 'data-cleaning-and-visualization/scripts'
ANALYSIS = SKILLS / 'problem-doc-model-selector/scripts'
ROUTE = SKILLS / 'modeling-paper-rubric-and-model-selector/scripts/build_model_route.py'
BUILD = SKILLS / 'model-code-and-result-generator/scripts/build_result_contracts.py'
MEMORY = SKILLS / 'context-memory-keeper/scripts/update_workflow_memory.py'
for folder in (DATA, ORCH, ANALYSIS):
    sys.path.insert(0, str(folder))
import analyze_problem
import workflow_guard
from data_inputs import bind_question, current_cleaning_report, validate_handoff
from clean_data import read_tables
from tabular_inputs import read_delimited


class AttachmentHandoff(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix='mathmodel-handoff-')
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        self.files = self.root / 'problem_files'
        self.files.mkdir()
        self.out = self.root / 'paper_output'
        (self.files / 'topic.md').write_bytes('## 问题一\n计算出库金额。\n'.encode())

    def invoke(self, script, *args, success=True):
        result = subprocess.run([sys.executable, str(script), *args], cwd=self.root,
                                env={**os.environ, 'PYTHONUTF8': '1', 'PYTHONDONTWRITEBYTECODE': '1'},
                                capture_output=True, encoding='utf-8', timeout=90)
        self.assertEqual(result.returncode, 0 if success else 1, result.stdout + result.stderr)
        self.assertNotIn('Traceback', result.stderr)
        return result

    def read(self, path):
        return json.loads((self.out / path).read_text(encoding='utf-8'))

    def write(self, path, obj):
        (self.out / path).write_text(json.dumps(obj, ensure_ascii=False), encoding='utf-8')

    def setup_tables(self):
        w = Workbook()
        w.active.title = '示例'
        w.active.append(['货号', '数量'])
        w.active.append(['999', 100])
        live = w.create_sheet('明细')
        live.append(['货号', '数量', '税率', '库位'])
        live.append(['001', 0, 0.15, 7])
        live.append(['010', 20, 0.15, 12])
        for row in (2, 3):
            live[f'C{row}'].number_format = '0%'
            live[f'D{row}'].number_format = '000'
        w.save(self.files / '出库.xlsx')
        w.close()
        (self.files / '定价.tsv').write_bytes('货号\t含税单价\n010\t2\n001\t3\n'.encode('gb18030'))
        (self.files / 'result.csv').write_bytes(b'code,value\n555,999\n')
        self.invoke(ORCH / 'preflight_check.py')
        self.invoke(ANALYSIS / 'analyze_problem.py')
        analysis = self.read('step1/problem_analysis.json')
        self.assertEqual({Path(f['path']).name for f in analysis['data_files']}, {'出库.xlsx', '定价.tsv'})
        self.assertEqual(analysis['questions'][0]['summary'], '计算出库金额。')
        analysis['questions'][0].update(
            data_source='problem_files/出库.xlsx', sheet='明细', required_fields=['货号', '数量'],
            additional_sources=[{'data_source': 'problem_files/定价.tsv', 'required_fields': ['货号', '含税单价']}])
        self.write('step1/problem_analysis.json', analysis)
        self.invoke(ROUTE)
        self.invoke(DATA / 'run_pipeline.py', '--plan-only')
        self.assertFalse(list(self.out.rglob('*.png')))
        self.invoke(ORCH / 'workflow_guard.py', '--step', 'S3')

    def test_mapping_reaches_plans_memory_and_modeling(self):
        self.setup_tables()
        report = current_cleaning_report(self.root)
        plan = self.read('plan/data_plan.json')
        inputs = plan['question_links'][0]['inputs']
        self.assertEqual([(i['path'], i['sheet']) for i in inputs],
                         [('problem_files/出库.xlsx', '明细'), ('problem_files/定价.tsv', None)])
        profile = next(p for p in plan['data_files'] if p['sheet'] == '明细')
        self.assertEqual(profile['numeric_columns'], ['数量', '税率'])
        self.assertEqual(profile['identifier_candidates'], ['货号', '库位'])
        self.assertEqual([(h['kind'], h['count']) for h in profile['display_hints']],
                         [('percent', 2), ('zero_padded', 2)])
        self.assertIn('001,0,0.15,7', (self.root / inputs[0]['cleaned_output']).read_text(encoding='utf-8-sig'))
        self.assertTrue(validate_handoff(self.root, report))
        self.invoke(ORCH / 'workflow_guard.py', '--status')
        self.invoke(MEMORY)
        snapshot = self.read('context/workflow_memory.json')
        self.assertTrue(snapshot['data_stage_passed'])
        self.assertEqual(snapshot['planned_inputs'][0]['tables'][0]['sheet'], '明细')
        self.assertEqual(len(snapshot['planned_inputs'][0]['tables']), 2)
        self.invoke(BUILD)
        probe = self.out / 'code/modeling/probe.py'
        probe.write_text(
            'from result_contract_io import load_current_dataset, numeric_frame, PROJECT_ROOT\n'
            'frame, _ = load_current_dataset(PROJECT_ROOT, sheet="明细")\n'
            'assert list(numeric_frame(frame)) == ["数量", "税率"]\n'
            'assert list(frame["货号"]) == ["001", "010"]\n', encoding='utf-8')
        self.invoke(probe)
        # No automatic join on a guessed key. The agent must implement this question.
        self.invoke(self.out / 'code/modeling/run_modeling.py', success=False)
        self.assertEqual(self.read('results/run_manifest.json')['status'], 'FAIL')

    def test_mismatched_plan_and_stale_plots_cannot_be_reused(self):
        self.setup_tables()
        report = current_cleaning_report(self.root)
        plots = self.read('plan/visualization_plan.json')
        original = plots['figures'][0]['data_source']
        plots['figures'][0]['data_source'] = next(d['cleaned_output'] for d in report['datasets'] if d['sheet'] == '示例')
        self.write('plan/visualization_plan.json', plots)
        with self.assertRaises(ValueError):
            validate_handoff(self.root, report)
        self.invoke(BUILD, success=False)
        self.invoke(DATA / 'generate_paper_figures_from_plan.py', success=False)
        plots['figures'][0]['data_source'] = original
        self.write('plan/visualization_plan.json', plots)
        plan = self.read('plan/data_plan.json')
        plan['question_links'][0]['inputs'].pop()
        self.write('plan/data_plan.json', plan)
        with self.assertRaises(ValueError):
            validate_handoff(self.root, report)
        self.invoke(DATA / 'build_data_visualization_plan.py')
        route = self.read('plan/model_route.json')
        route['questions'][0]['sheet'] = '缺失'
        self.write('plan/model_route.json', route)
        self.invoke(ORCH / 'workflow_guard.py', '--step', 'S3', success=False)
        self.invoke(DATA / 'build_data_visualization_plan.py')
        self.assertEqual(self.read('plan/data_plan.json')['question_links'][0]['binding_status'], 'needs_binding')
        self.invoke(ORCH / 'workflow_guard.py', '--step', 'S3', success=False)

    def test_omitted_sheet_and_missing_hash_are_rejected(self):
        self.setup_tables()
        path = 'data_cleaned/cleaning_report.json'
        report = self.read(path)
        report['datasets'] = [d for d in report['datasets'] if d.get('sheet') != '示例']
        self.write(path, report)
        with self.assertRaisesRegex(ValueError, 'worksheet'):
            current_cleaning_report(self.root)
        report['input_hashes'].pop('problem_files/定价.tsv')
        self.write(path, report)
        with self.assertRaisesRegex(ValueError, 'hash'):
            current_cleaning_report(self.root)

    def test_diagnostic_scan_cannot_overwrite_managed_report(self):
        (self.files / 'flow.csv').write_bytes(b'id,x\n1,3\n')
        self.invoke(ORCH / 'preflight_check.py')
        self.invoke(DATA / 'robust_loader.py')
        report = self.out / 'data_cleaned/load_report.json'
        original = report.read_bytes()
        result = self.invoke(DATA / 'robust_loader.py', '--input-dir', 'problem_files')
        self.assertIs(json.loads(result.stdout)['input_manifest_used'], False)
        self.assertEqual(original, report.read_bytes())
        (self.files / 'flow.csv').write_bytes(b'id,x\n1,9\n')
        self.invoke(ANALYSIS / 'analyze_problem.py', success=False)

    def test_changed_inventory_cannot_reuse_analysis(self):
        self.invoke(ORCH / 'preflight_check.py')
        self.invoke(ANALYSIS / 'analyze_problem.py')
        self.invoke(ROUTE)
        (self.files / 'new.csv').write_bytes(b'id,n\n2,3\n')
        self.invoke(ORCH / 'workflow_guard.py', '--status')
        self.assertEqual(self.read('qa/workflow_guard_report.json')['next_step'], 'S0')
        self.invoke(ORCH / 'preflight_check.py')
        self.invoke(ROUTE, success=False)
        self.invoke(ORCH / 'workflow_guard.py', '--status')
        self.assertEqual(self.read('qa/workflow_guard_report.json')['next_step'], 'S1')
        self.invoke(ANALYSIS / 'analyze_problem.py')
        self.invoke(ORCH / 'workflow_guard.py', '--status')
        self.assertEqual(self.read('qa/workflow_guard_report.json')['next_step'], 'S2')

    def test_route_cannot_drop_a_question(self):
        (self.files / 'topic.md').write_bytes('问题一：计算甲。\n问题二：计算乙。'.encode())
        self.invoke(ORCH / 'preflight_check.py')
        self.invoke(ANALYSIS / 'analyze_problem.py')
        self.invoke(ROUTE)
        route = self.read('plan/model_route.json')
        self.assertEqual(len(route['questions']), 2)
        route['questions'].pop()
        self.write('plan/model_route.json', route)
        self.invoke(ORCH / 'workflow_guard.py', '--status')
        self.assertEqual(self.read('qa/workflow_guard_report.json')['next_step'], 'S2')

    def test_scatter_preserves_numeric_spacing_and_source_scope(self):
        import matplotlib
        matplotlib.use('Agg')
        import matplotlib.pyplot as plt
        import pandas as pd
        import paper_figure_templates as templates
        from build_data_visualization_plan import build_visualization_plan
        from generate_paper_figures_from_plan import generate_one

        path = 'paper_output/data_cleaned/current.csv'
        columns = ['id', 'unused', 'temperature', 'kWh']
        profile = dict(cleaned_output=path, columns=columns, numeric_columns=columns[1:],
                       categorical_columns=['id'], identifier_candidates=['id'])
        link = dict(inputs=[dict(cleaned_output=path)], binding_status='bound',
                    required_fields=['temperature', 'kWh'])
        figures = build_visualization_plan({'data_files': [profile], 'question_links': [link]}, [
            {'question_id': 'Q2', 'figures': ['数据概览图', '结果对比图', '敏感性分析图']}])['figures']
        overview = figures[0]
        self.assertEqual(overview['chart_type'], 'scatter')
        self.assertEqual(overview['numeric_columns'], ['temperature', 'kWh'])
        self.assertEqual(overview['candidate_y'], ['kWh'])
        for figure in figures[1:]:
            self.assertTrue(generate_one(figure)['placeholder'])
        df = pd.DataFrame([['001', '0', '10', '1'], ['010', '0', '2', '7'], ['100', '0', '5', '']],
                          columns=columns)
        with patch.object(templates, 'save_figure') as save:
            templates.plot_scatter(df, overview, self.root / 'example.png')
            fig = save.call_args.args[0]
            self.addCleanup(plt.close, fig)
            ax = fig.axes[0]
            self.assertEqual(ax.collections[0].get_offsets().tolist(), [[10, 1], [2, 7]])
            self.assertIn('2/3', ax.texts[0].get_text())

    def test_question_number_gaps_repeats_and_adjacent_headings(self):
        good = analyze_problem.build_analysis('## 问题一\n**问题二**：计算费用', [], [])
        self.assertEqual([q['id'] for q in good['questions']], ['Q1', 'Q2'])
        for text in ('问题一：甲\n问题一：乙', '问题一：甲\n问题三：乙'):
            analysis = analyze_problem.build_analysis(text, [], [])
            self.assertEqual(analysis['extraction_status'], 'NEEDS_REVIEW')
            self.assertEqual(len(analysis['questions']), 2)

    def test_missing_fields_and_conflicting_no_table(self):
        report = [{'path': 'problem_files/x.csv', 'columns': ['value'], 'rows_after': 3, 'cleaned_output': 'x.csv'}]
        for config in ({'required_fields': ['missing']}, {'no_table_reason': ' '},
                       {'no_table_reason': 'analytic', 'data_source': 'problem_files/x.csv'},
                       {'additional_sources': [{'data_source': 'problem_files/x.csv'}]}):
            with self.subTest(config=config):
                self.assertEqual(bind_question(self.root, config, report)['binding_status'], 'needs_binding')
        self.assertEqual(bind_question(self.root, {'no_table_reason': 'analytic'}, report)['binding_status'], 'no_table')

    def test_quoted_delimiters_empty_records_and_literal_error_text(self):
        path = self.files / 'flow.csv'
        path.write_bytes(b'"x;y",note\r\n000,"a\rb"\r\n\r\n001,#DIV/0!\r\n')
        rows, meta = read_delimited(path)
        self.assertEqual(meta['delimiter'], ',')
        self.assertEqual(rows, [['x;y', 'note'], ['000', 'a\rb'], ['', ''], ['001', '#DIV/0!']])
        path.write_bytes(b'x,y;z\n1,2;3\n')
        with self.assertRaisesRegex(ValueError, 'ambiguous'):
            read_tables(path)
        path.write_bytes(b'code, code\n01,02\n')
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            read_tables(path)

    def test_later_quoted_header_fields_do_not_confuse_dialect_detection(self):
        path = self.files / 'flow.csv'
        separators = (',', ';', '\t')
        labels = ['standard', 'w\nx', 'a"b', 'x,;z', 'a,b', 'c;d', 't\tz',
                  ' alpha ', 'a', 'x,"w;z"', 'x"y,z;t']
        cases = product(separators, (2, 3), (0, 1), labels, ('utf-8', 'gb18030', 'utf-16'))
        for sep, width, pos, label, encoding in cases:
            # csv.writer omits quotes for a standalone alternative separator.
            # Such headers are deliberately ambiguous and tested separately.
            if not any(t in label for t in (sep, '"', '\n')) and any(t in label for t in separators):
                continue
            header = ['站点', '价格', '季度'][:width]
            header[pos] = label
            rows = [header, ['001', '7.5', '春天'][:width], ['000', 'NA', ''][:width]]
            with self.subTest(sep=sep, encoding=encoding, header=header):
                with path.open('w', encoding=encoding, newline='') as f:
                    csv.writer(f, delimiter=sep).writerows(rows)
                actual, parsing = read_delimited(path)
                self.assertEqual(actual, rows)
                self.assertEqual(parsing['delimiter'], sep)

    def test_redirected_legacy_console_emits_utf8(self):
        with patch.dict(os.environ, {'PYTHONIOENCODING': 'cp1252'}):
            # With no managed inputs, these must report a diagnostic, not an encoding exception.
            self.invoke(DATA / 'visualize_data.py', success=False)
            self.invoke(DATA / 'generate_paper_figures_from_plan.py')
            (self.files / '原料.csv').write_bytes(b'id,value\n001,3\n')
            self.invoke(ORCH / 'preflight_check.py')
            self.invoke(ANALYSIS / 'analyze_problem.py')
            self.invoke(ROUTE)
            self.invoke(DATA / 'robust_loader.py')
            self.invoke(DATA / 'clean_data.py')
            result = self.invoke(DATA / 'build_data_visualization_plan.py')
            self.assertIn('已生成数据处理计划', result.stdout)

    def test_status_runs_each_phase_only_once(self):
        calls = []
        def checker(step):
            calls.append(step)
            return {'step': step, 'status': 'PASS', 'failures': []}
        with patch.dict(workflow_guard.CHECKERS, {step: lambda s=step: checker(s) for step in workflow_guard.STEP_ORDER}):
            report = workflow_guard.evaluate_status()
        self.assertEqual(calls, workflow_guard.STEP_ORDER)
        self.assertEqual(report['status'], 'COMPLETE')


if __name__ == '__main__':
    unittest.main()
