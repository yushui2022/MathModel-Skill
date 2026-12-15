"""Manifest-bound inputs shared by the Standard data helpers."""
from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path, PureWindowsPath


def configure_utf8_stdio() -> None:
    """Redirected Windows processes can inherit a non-Unicode code page."""
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, 'reconfigure'):
            stream.reconfigure(encoding='utf-8', errors='replace')


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open('rb') as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b''):
            digest.update(block)
    return digest.hexdigest()


def project_path(root: Path, value: object) -> Path:
    if not isinstance(value, str) or not value.strip() or '\x00' in value:
        raise ValueError('Expected a nonempty project-relative path')
    text = value.replace('\\', '/')
    if Path(text).is_absolute() or PureWindowsPath(text).drive or ':' in text or '..' in text.split('/'):
        raise ValueError(f'Path must be project-relative: {value}')
    path = (root / text).resolve()
    if path == root.resolve() or not path.is_relative_to(root.resolve()):
        raise ValueError(f'Path escapes project: {value}')
    return path


def manifest_entries(root: Path) -> list[tuple[Path, dict]]:
    """Resolve each declared input exactly once. Do not discover unlisted files."""
    manifest_path = project_path(root, 'paper_output/input_manifest.json')
    manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
    if not isinstance(manifest, dict) or not isinstance(manifest.get('entries'), list):
        raise ValueError('Invalid input manifest; rerun preflight before cleaning')
    resolved, seen = [], set()
    for entry in manifest['entries']:
        if not isinstance(entry, dict):
            raise ValueError('Invalid input manifest entry')
        path = project_path(root, entry.get('path'))
        if path in seen:
            raise ValueError(f'Duplicate input: {entry.get("path")}')
        seen.add(path)
        resolved.append((path, entry))
    return resolved


def modeling_inputs(root: Path) -> tuple[list[Path], list[dict]]:
    files, skipped = [], []
    for path, entry in manifest_entries(root):
        if entry.get('role') != 'raw_data' or entry.get('usable_for_modeling') is not True:
            skipped.append({'path': entry.get('path'), 'role': entry.get('role'),
                            'reason': 'not approved raw modeling data'})
            continue
        if not path.is_file() or sha256_file(path) != entry.get('sha256'):
            raise ValueError(f'Input missing or changed; rerun preflight: {entry.get("path")}')
        files.append(path)
    return sorted(files, key=lambda p: p.as_posix()), skipped


def current_cleaning_report(root: Path) -> dict:
    path = project_path(root, 'paper_output/data_cleaned/cleaning_report.json')
    report = json.loads(path.read_text(encoding='utf-8'))
    if not isinstance(report, dict) or report.get('status') != 'PASS' or report.get('errors'):
        raise ValueError('Cleaning has not passed; inspect cleaning_report.json')
    hashes = report.get('input_hashes')
    if not isinstance(hashes, dict) or 'paper_output/input_manifest.json' not in hashes:
        raise ValueError('Cleaning report has no input provenance')
    for name, expected in hashes.items():
        target = project_path(root, name)
        if not target.is_file() or sha256_file(target) != expected:
            raise ValueError(f'Cleaning input changed: {name}')
    # Every input was hashed above. Compare to the preflight hash without
    # streaming large workbooks again just to reconstruct the approved set.
    approved = {}
    for source, entry in manifest_entries(root):
        if entry.get('role') == 'raw_data' and entry.get('usable_for_modeling') is True:
            digest = hashes.get(source.relative_to(root).as_posix())
            if not digest or digest != entry.get('sha256'):
                raise ValueError(f'Cleaning report has no current input hash: {source.name}')
            approved[source] = entry
    datasets = report.get('datasets')
    if not isinstance(datasets, list):
        raise ValueError('Cleaning report must contain a dataset list')
    seen_sources, seen_outputs = set(), set()
    for dataset in datasets:
        if not isinstance(dataset, dict):
            raise ValueError('Invalid cleaned dataset record')
        source = project_path(root, dataset.get('path'))
        sheet = dataset.get('sheet')
        if sheet is not None and not isinstance(sheet, str):
            raise ValueError('Invalid worksheet name')
        identity = (source, sheet)
        if source not in approved or identity in seen_sources:
            raise ValueError(f'Unapproved or duplicate dataset: {identity}')
        if hashes[source.relative_to(root).as_posix()] != dataset.get('source_sha256'):
            raise ValueError(f'Dataset source is not bound to cleaning inputs: {source}')
        output = project_path(root, dataset['cleaned_output'])
        directory = project_path(root, 'paper_output/data_cleaned')
        if not output.is_relative_to(directory) or output in seen_outputs:
            raise ValueError(f'Invalid or duplicate cleaned output: {output}')
        if not output.is_file() or sha256_file(output) != dataset['output_sha256']:
            raise ValueError(f'Cleaned output changed: {dataset["cleaned_output"]}')
        seen_sources.add(identity)
        seen_outputs.add(output)
    # Include empty/ignored sheets only when the reader explicitly explains them.
    accounted = set(seen_sources)
    for item in report.get('skipped_files', []):
        if isinstance(item, dict) and str(item.get('reason') or '').strip():
            accounted.add((project_path(root, item.get('path')), item.get('sheet')))
    for source, entry in approved.items():
        sheets = {s['name'] for s in entry.get('sheets', [])}
        if sheets and report.get('acceptance_scope') == 'LOSS_PRESERVING_IMPORT_ONLY':
            if sheets != {name for path, name in accounted if path == source}:
                raise ValueError(f'Cleaning report does not account for all worksheets: {source.name}')
        elif not any(path == source for path, _ in accounted):
            raise ValueError(f'Cleaning report omits an approved source without a reason: {source.name}')
    return report


def current_cleaned_files(root: Path) -> list[Path]:
    """Never discover modeling inputs by recursively scanning historical runs."""
    report = current_cleaning_report(root)
    return [project_path(root, item['cleaned_output']) for item in report['datasets']]


def cleaning_evidence_files(root: Path) -> list[Path]:
    report = current_cleaning_report(root)
    names = {'paper_output/data_cleaned/cleaning_report.json', *report['input_hashes']}
    names.update(item['cleaned_output'] for item in report['datasets'])
    return sorted(project_path(root, name) for name in names)


def select_dataset(root: Path, datasets: list[dict], *, source=None, sheet=None) -> dict:
    """Use the same original-file and worksheet selection for planning and modeling."""
    requested = project_path(root, source) if source is not None else None
    matches = [item for item in datasets
               if (requested is None or project_path(root, item['path']) == requested)
               and (sheet is None or item.get('sheet') == sheet)]
    if len(matches) != 1:
        raise ValueError('Select exactly one current dataset using data_source and sheet; '
                         f'found {len(matches)} matches for {source!r} / {sheet!r}')
    return matches[0]


def read_cleaned_csv(path: Path, *, limit=None):
    """Keep 001, NA, whitespace, empty observations and quoted line breaks intact."""
    import pandas as pd
    return pd.read_csv(path, encoding='utf-8-sig', dtype=str, keep_default_na=False,
                       skip_blank_lines=False, nrows=limit)


def identifier_candidate(name: str, series) -> bool:
    """Conservative preview only. Explicit model features are chosen by the caller."""
    label = name.lower().strip()
    return (label in {'id', 'code', '编号', '代码', '编码', '序号', '站号'}
            or label.endswith(('_id', '_code', '编号', '编码', '代码'))
            or bool(series.astype(str).str.fullmatch(r'0[0-9]+').any()))


def plan_inputs(root: Path) -> dict[str, str]:
    """Plan paths and field choices are specific to this import and model route."""
    names = ['paper_output/data_cleaned/cleaning_report.json', 'paper_output/plan/model_route.json']
    return {name: sha256_file(root / name) for name in names if (root / name).is_file()}


def bind_question(root: Path, question: dict, datasets: list[dict]) -> dict:
    """Resolve exactly one primary table per question, plus any declared join inputs."""
    bindings = []
    try:
        extra = question.get("additional_sources", [])
        if not isinstance(extra, list):
            raise ValueError("additional_sources must be a list")
        no_table = question.get("no_table_reason")
        declared = any(question.get(k) is not None for k in ("data_source", "sheet")) or bool(extra)
        if no_table is not None and (not isinstance(no_table, str) or not no_table.strip()):
            raise ValueError("no_table_reason must explain why the question needs no table")
        if no_table and (declared or question.get("required_fields")):
            raise ValueError("no_table_reason conflicts with explicit input tables")
        if no_table or (not datasets and not declared and not question.get("required_fields")):
            return {"binding_status": "no_table", "inputs": [], "reason": no_table or "No tabular data"}
        for item in [question, *extra]:
            if not isinstance(item, dict):
                raise ValueError("Each additional source needs a file or sheet")
            dataset = select_dataset(root, datasets, source=item.get("data_source"), sheet=item.get("sheet"))
            if not dataset.get("rows_after", dataset.get("rows")):
                raise ValueError(f"Selected table has no observations: {dataset['path']}")
            fields = item.get("required_fields", [])
            if not isinstance(fields, list) or any(field not in dataset["columns"] for field in fields):
                raise ValueError(f"Check required_fields {fields!r} against {dataset['columns']!r}")
            if any(b["cleaned_output"] == dataset["cleaned_output"] for b in bindings):
                raise ValueError("Duplicate table in question inputs")
            bindings.append({"path": dataset["path"], "sheet": dataset.get("sheet"),
                             "cleaned_output": dataset["cleaned_output"], "required_fields": fields})
        return {"binding_status": "bound", "inputs": bindings}
    except ValueError as exc:
        return {"binding_status": "needs_binding", "inputs": [], "reason": str(exc)}


def validate_handoff(root: Path, report: dict) -> list[Path]:
    """Check S3's current tables, question bindings and planned plot sources."""
    def load(name):
        path = project_path(root, 'paper_output/' + name)
        obj = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(obj, dict):
            raise ValueError(f'{name} must be a JSON object')
        return path, obj

    loader_path, loader = load('data_cleaned/load_report.json')
    if (loader.get('status') != 'PASS' or loader.get('errors')
            or loader.get('input_manifest_used') is not True
            or loader.get('input_manifest_sha256') != report['input_hashes']['paper_output/input_manifest.json']):
        raise ValueError('Invalid or stale load_report.json; rerun robust_loader.py')

    plan_path, plan = load('plan/data_plan.json')
    plots_path, plots = load('plan/visualization_plan.json')
    _, route = load('plan/model_route.json')
    hashes = plan_inputs(root)
    if any(item.get('input_hashes') != hashes for item in (plan, plots)):
        raise ValueError('Import or model route changed; rerun build_data_visualization_plan.py')
    if 'analysis_sha256' in route:
        analysis = project_path(root, 'paper_output/step1/problem_analysis.json')
        if not analysis.is_file() or route['analysis_sha256'] != sha256_file(analysis):
            raise ValueError('Problem analysis changed; regenerate the model route')

    def identities(items):
        return sorted((row['cleaned_output'], row['path'], row.get('sheet'), row['columns']) for row in items)

    if identities(plan['data_files']) != identities(report['datasets']):
        raise ValueError('Data profiles disagree with the current cleaning report')
    expected = {}
    for question in route['questions']:
        qid = str(question.get('question_id') or question.get('id') or '').strip().upper()
        if not qid or qid in expected:
            raise ValueError('Missing or duplicate question ID')
        binding = bind_question(root, question, report['datasets'])
        if binding['binding_status'] == 'needs_binding':
            raise ValueError(f"{qid}: {binding['reason']}; fix model_route.json and regenerate plans")
        expected[qid] = binding
    if 'analysis_sha256' in route:
        _, analysis = load('step1/problem_analysis.json')
        ids = [str(q.get('id') or q.get('question_id') or '').strip().upper() for q in analysis['questions']]
        if len(ids) != len(expected) or set(ids) != set(expected):
            raise ValueError('Model route must cover each question in the analysis exactly once')
    links = plan['question_links']
    if not expected or len(links) != len(expected) or {link['question_id'] for link in links} != set(expected):
        raise ValueError('Question IDs differ between data_plan.json and model_route.json')
    for link in links:
        binding = expected[link['question_id']]
        if (link.get('inputs') != binding['inputs'] or link.get('binding_status') != binding['binding_status']
                or link.get('required_fields') != (binding['inputs'][0]['required_fields'] if binding['inputs'] else [])):
            raise ValueError(f"{link['question_id']}: data plan does not match declared tables")
    if not isinstance(plots['figures'], list):
        raise ValueError('Expected a list of planned figures')
    for figure in plots['figures']:
        qid = figure['question_id']
        inputs = expected[qid]['inputs']
        primary = inputs[0]['cleaned_output'] if inputs else ''
        if figure.get('data_source') != primary or figure.get('inputs') != inputs:
            raise ValueError(f'{qid}: planned plot sources do not match declared tables')
    return [loader_path, plan_path, plots_path]
