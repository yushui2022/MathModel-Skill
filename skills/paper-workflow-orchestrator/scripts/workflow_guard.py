from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'quality-assurance-auditor/scripts'))
from evidence_policy import accepted_status, policy_errors

sys.path.insert(0, str(Path(__file__).resolve().parent))
from delivery_scope import PAPERS, STOPS, TARGETS, read_goal
from installation import no_links


BASE_DIR = Path.cwd().resolve()
OUTPUT_DIR = BASE_DIR / "paper_output"
REPORT_JSON = OUTPUT_DIR / "qa" / "workflow_guard_report.json"
REPORT_MD = OUTPUT_DIR / "qa" / "workflow_guard_report.md"

STEP_ORDER = ["S0", "S1", "S2", "S3", "S4", "S5", "S6", "S7", "S8"]

STEP_RECOVERY = {
    "S0": {
        "recommended_skill": "paper-workflow-orchestrator",
        "action": "运行 preflight_check.py，生成 preflight_report.json 与 input_manifest.json。",
    },
    "S1": {
        "recommended_skill": "problem-doc-model-selector",
        "action": "解析题面并生成 paper_output/step1/problem_analysis.json。",
    },
    "S2": {
        "recommended_skill": "modeling-paper-rubric-and-model-selector",
        "action": "生成 model_route.json、rubric_alignment.json 与 scoring_strategy.md。",
    },
    "S3": {
        "recommended_skill": "data-cleaning-and-visualization",
        "action": "核对失败项。先诊断和导入，按问指定 data_source 与 sheet，重建数据和图表计划。",
    },
    "S4": {
        "recommended_skill": "model-code-and-result-generator",
        "action": "生成 paper_output/code/modeling/ 下的 q*_model.py 与 run_modeling.py。",
    },
    "S5": {
        "recommended_skill": "model-code-and-result-generator",
        "action": "实际运行 run_modeling.py，生成 model_results、metrics、conclusions、table_index 与 run_manifest。",
    },
    "S6": {
        "recommended_skill": "quality-assurance-auditor",
        "action": "运行 evidence_gate.py --mode official，未通过则回补结果证据。",
    },
    "S7": {
        "recommended_skill": "paper-formal-writer",
        "action": "执行写作计划、章节审计、必要的局部修复、确定性合并与全文统一改写；S7 PASS 后再生成正式 Word。",
    },
    "S8": {
        "recommended_skill": "paper-formal-writer",
        "action": "运行 check_paper_format.py 并修复格式门禁失败项。",
    },
}

SKILL_REQUIREMENTS = {
    "paper-workflow-orchestrator": {
        "required_step": "S0",
        "handoff": "总入口只负责判定阶段和路由；预检未通过时不得进入任何子 skill。",
    },
    "problem-doc-model-selector": {
        "required_step": "S0",
        "handoff": "预检通过后才能审题，输出 problem_analysis.json 后回到 orchestrator。",
    },
    "modeling-paper-rubric-and-model-selector": {
        "required_step": "S1",
        "handoff": "题意结构化完成后才能生成 model_route/rubric_alignment。",
    },
    "authoritative-data-harvester": {
        "required_step": "S1",
        "handoff": "外部数据检索必须围绕已解析的题意和子问题进行，检索结果回填 crawled_data/ 或 data_plan。",
    },
    "data-cleaning-and-visualization": {
        "required_step": "S2",
        "handoff": "模型路线和评分点明确后才能清洗数据、规划图表和生成 load_report。",
    },
    "model-code-and-result-generator": {
        "required_step": "S3",
        "handoff": "数据/图表计划和 load_report 通过后才能生成或运行建模代码。",
    },
    "quality-assurance-auditor": {
        "required_step": "S5",
        "handoff": "结果证据具备后才能做 evidence gate；失败时回退补齐结果、表格、图表或结论。",
    },
    "paper-micro-unit-generator": {
        "required_step": "S6",
        "handoff": "正式模式只处理 repair_queue.json 中的局部修复；legacy/quickstart 产物不得使用正式文件名。",
    },
    "paper-formal-writer": {
        "required_step": "S6",
        "handoff": "证据门禁 PASS 后才能进入正式成稿；未 PASS 时只能生成草稿或待写清单。",
    },
    "context-memory-keeper": {
        "required_step": "S0",
        "handoff": "记忆更新必须记录当前 workflow 阶段、已完成产物、阻塞项和下一步，不得改变阶段顺序。",
    },
}


def configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def rel(path: Path) -> str:
    try:
        return path.resolve().relative_to(BASE_DIR).as_posix()
    except Exception:
        return str(path).replace("\\", "/")


def load_json(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        return {"__error__": f"{type(exc).__name__}: {exc}"}


def status_of(item: Any) -> str:
    if not isinstance(item, dict):
        return ""
    return str(item.get("status") or item.get("evidence_status") or "").strip()


def normalize_artifact(path_text: object) -> str:
    path = Path(str(path_text or "").strip())
    if not path.is_absolute():
        path = BASE_DIR / path
    return rel(path)


def resolve_artifact(path_text: object) -> Path:
    path = Path(str(path_text or "").strip())
    return path if path.is_absolute() else BASE_DIR / path


def resolve_authoring_path(path_text: object) -> Path:
    normalized = str(path_text or "").strip().replace("\\", "/")
    if (
        not normalized
        or normalized.startswith("/")
        or normalized.startswith("//")
        or re.match(r"^[A-Za-z]:/", normalized)
        or ".." in Path(normalized).parts
    ):
        raise ValueError(f"写作契约路径必须位于项目目录内：{path_text!r}")
    path = (BASE_DIR / Path(normalized)).resolve()
    if not path.is_relative_to(BASE_DIR):
        raise ValueError(f"写作契约路径逃逸项目目录：{path_text!r}")
    return path


def sha256_file(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def contract_hash_failures(contract_data: Any, label: str) -> list[str]:
    hashes = contract_data.get("input_hashes") if isinstance(contract_data, dict) else None
    if not isinstance(hashes, dict) or not hashes:
        return [f"{label} 缺少 input_hashes。"]
    failures: list[str] = []
    for path_text, expected_hash in hashes.items():
        try:
            path = resolve_authoring_path(path_text)
        except ValueError as exc:
            failures.append(str(exc))
            continue
        if not path.is_file():
            failures.append(f"{label} 输入已缺失：{path_text}")
        elif sha256_file(path) != str(expected_hash or "").strip().lower():
            failures.append(f"{label} 输入已变化：{path_text}")
    return failures


def recorded_file_failures(entry: Any, label: str) -> list[str]:
    if not isinstance(entry, dict):
        return [f"{label} 不是对象。"]
    path_text = entry.get("path")
    if not str(path_text or "").strip():
        return [f"{label} 缺少 path。"]
    path = resolve_artifact(path_text)
    if not path.exists() or not path.is_file():
        return [f"{label} 文件不存在：{normalize_artifact(path_text)}"]
    failures: list[str] = []
    expected_hash = str(entry.get("sha256") or "").strip().lower()
    if not expected_hash:
        failures.append(f"{label} 缺少 sha256：{normalize_artifact(path_text)}")
    elif sha256_file(path) != expected_hash:
        failures.append(f"{label} 内容已变化：{normalize_artifact(path_text)}")
    expected_size = entry.get("bytes")
    if expected_size not in (None, ""):
        try:
            if int(expected_size) != path.stat().st_size:
                failures.append(f"{label} 大小已变化：{normalize_artifact(path_text)}")
        except (TypeError, ValueError):
            failures.append(f"{label} bytes 字段无效：{expected_size}")
    return failures


def check_json_file(path: Path, failures: list[str]) -> Any:
    data = load_json(path)
    if data is None:
        failures.append(f"缺少文件：{rel(path)}")
        return None
    if isinstance(data, dict) and data.get("__error__"):
        failures.append(f"JSON 无法读取：{rel(path)} ({data['__error__']})")
        return None
    return data


def check_text_file(path: Path, failures: list[str]) -> None:
    if not path.exists():
        failures.append(f"缺少文件：{rel(path)}")
    elif path.is_file() and path.stat().st_size == 0:
        failures.append(f"文件为空：{rel(path)}")


def question_ids(model_route: Any) -> list[str]:
    questions = model_route.get("questions") if isinstance(model_route, dict) else []
    result: list[str] = []
    if isinstance(questions, list):
        for item in questions:
            if isinstance(item, dict):
                qid = str(item.get("question_id") or item.get("id") or "").strip()
                if qid:
                    result.append(qid)
    return sorted(set(result))


def check_s0() -> dict[str, Any]:
    failures: list[str] = []
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from installation import installation_errors
    marker = json.loads((Path(__file__).resolve().parents[1] / "MATHMODEL_EDITION.json").read_text(encoding="utf-8"))
    failures.extend(installation_errors(BASE_DIR, marker["version"]))
    report = check_json_file(OUTPUT_DIR / "preflight_report.json", failures)
    manifest = check_json_file(OUTPUT_DIR / "input_manifest.json", failures)
    if not isinstance(report, dict) or report.get("status") != "PASS":
        failures.append("preflight_report.json status 不是 PASS。")
    if not isinstance(manifest, dict):
        failures.append("input_manifest.json 必须是对象。")
    if isinstance(manifest, dict):
        entries = manifest.get("entries")
        if not isinstance(entries, list):
            failures.append("input_manifest.json 缺少 entries 列表。")
        summary = manifest.get("summary") if isinstance(manifest.get("summary"), dict) else {}
        if summary.get("problem_statement_count", 0) < 1:
            failures.append("input_manifest.json 中没有可解析题面文件。")
        if isinstance(entries, list):
            from preflight_check import list_problem_files
            known = {(BASE_DIR / str(e["path"])).resolve() for e in entries if isinstance(e, dict) and e.get("path")}
            if any(p.resolve() not in known for p in list_problem_files(BASE_DIR)):
                failures.append("problem_files/ 有新增附件，请重新预检并核对来源。")
            for entry in entries:
                failures.extend(recorded_file_failures(entry, "输入附件"))
    return {"step": "S0", "name": "准入预检", "status": "PASS" if not failures else "FAIL", "failures": failures}


def check_s1() -> dict[str, Any]:
    failures: list[str] = []
    analysis = check_json_file(OUTPUT_DIR / "step1" / "problem_analysis.json", failures)
    if isinstance(analysis, dict) and not analysis.get('__error__'):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'problem-doc-model-selector/scripts'))
        from review_problem import review_errors
        failures.extend(review_errors(BASE_DIR, analysis))
    return {"step": "S1", "name": "审题分析", "status": "PASS" if not failures else "FAIL", "failures": failures}


def check_s2() -> dict[str, Any]:
    failures: list[str] = []
    model_route = check_json_file(OUTPUT_DIR / "plan" / "model_route.json", failures)
    check_json_file(OUTPUT_DIR / "plan" / "rubric_alignment.json", failures)
    check_text_file(OUTPUT_DIR / "plan" / "scoring_strategy.md", failures)
    if not question_ids(model_route):
        failures.append("model_route.json 中没有 question_id/id，无法追踪子问题。")
    if isinstance(model_route, dict) and "analysis_sha256" in model_route:
        analysis_path = OUTPUT_DIR / "step1/problem_analysis.json"
        analysis = check_json_file(analysis_path, failures)
        if not analysis_path.is_file() or model_route["analysis_sha256"] != sha256_file(analysis_path):
            failures.append("题意分析已变化，需更新模型路线。")
        elif (question_ids(model_route) != question_ids(analysis)
              or len(question_ids(model_route)) != len(model_route.get("questions") or [])):
            failures.append("模型路线必须逐一覆盖审题确认的问题，不能遗漏或重复题号。")
    return {"step": "S2", "name": "模型路线", "status": "PASS" if not failures else "FAIL", "failures": failures}


def check_s3() -> dict[str, Any]:
    failures: list[str] = []
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "data-cleaning-and-visualization/scripts"))
    from data_inputs import current_cleaning_report, validate_handoff
    try:
        validate_handoff(BASE_DIR, current_cleaning_report(BASE_DIR))
    except (ValueError, OSError, KeyError, TypeError, AttributeError) as exc:
        failures.append(f"Data import is stale or failed: {exc}")
    index = check_json_file(OUTPUT_DIR / "figure_index.json", failures)
    if not isinstance(index, dict) or not isinstance(index.get("figures"), list):
        failures.append("figure_index.json 缺少 figures 列表。")
    return {"step": "S3", "name": "数据与图表计划", "status": "PASS" if not failures else "FAIL", "failures": failures}


def check_s4() -> dict[str, Any]:
    failures: list[str] = []
    modeling_dir = OUTPUT_DIR / "code" / "modeling"
    if not modeling_dir.exists():
        failures.append(f"缺少建模代码目录：{rel(modeling_dir)}")
    else:
        scripts = sorted(modeling_dir.glob("q*_model.py"))
        if not scripts:
            failures.append("paper_output/code/modeling/ 中没有 q*_model.py。")
        if not (modeling_dir / "run_modeling.py").exists():
            failures.append("缺少 paper_output/code/modeling/run_modeling.py。")
    return {"step": "S4", "name": "建模代码", "status": "PASS" if not failures else "FAIL", "failures": failures}


def _items(data: Any, key: str) -> list[dict[str, Any]]:
    if not isinstance(data, dict) or not isinstance(data.get(key), list):
        return []
    return [item for item in data[key] if isinstance(item, dict)]


def check_s5() -> dict[str, Any]:
    failures: list[str] = []
    model_results = check_json_file(OUTPUT_DIR / "results" / "model_results.json", failures)
    run_manifest = check_json_file(OUTPUT_DIR / "results" / "run_manifest.json", failures)
    metrics = check_json_file(OUTPUT_DIR / "results" / "metrics.json", failures)
    conclusions = check_json_file(OUTPUT_DIR / "results" / "conclusions.json", failures)
    table_index = check_json_file(OUTPUT_DIR / "tables" / "table_index.json", failures)
    runs = run_manifest.get("runs", []) if isinstance(run_manifest, dict) else []
    run_scripts = {
        normalize_artifact(run.get("script"))
        for run in runs
        if isinstance(run, dict)
    }
    if isinstance(run_manifest, dict) and str(run_manifest.get("status") or "").upper() != "PASS":
        failures.append("run_manifest.json status 不是 PASS。")
    for run in runs:
        if not isinstance(run, dict):
            continue
        script_path = resolve_artifact(run.get("script"))
        script_hash = str(run.get("script_sha256") or "").strip().lower()
        if not script_path.exists():
            failures.append(f"run_manifest 建模脚本不存在：{normalize_artifact(run.get('script'))}")
        elif not script_hash:
            failures.append(f"run_manifest 建模脚本缺少 hash：{normalize_artifact(run.get('script'))}")
        elif sha256_file(script_path) != script_hash:
            failures.append(f"建模脚本在运行后已变化：{normalize_artifact(run.get('script'))}")
        for entry in run.get("input_files", []) or []:
            failures.extend(recorded_file_failures(entry, "建模输入"))
        for entry in run.get("output_artifacts", []) or []:
            failures.extend(recorded_file_failures(entry, "建模输出"))

    for item in _items(model_results, "questions"):
        qid = str(item.get("question_id") or "UNKNOWN")
        state = status_of(item)
        if not accepted_status(item):
            failures.append(f"{qid}: model_results 状态仍不是正式结果：{state or 'missing'}")
        provenance = item.get("execution_provenance")
        if not isinstance(provenance, dict):
            failures.append(f"{qid}: 缺少 execution_provenance，无法证明结果来自实际代码运行。")
        elif provenance.get("run_exit_code") not in (0, "0"):
            failures.append(f"{qid}: execution_provenance.run_exit_code 不是 0。")
        elif normalize_artifact(provenance.get("source_code_path")) not in run_scripts:
            failures.append(f"{qid}: run_manifest.json 中没有对应 source_code_path 的运行记录。")

    for label, data, key in (
        ("metrics", metrics, "items"),
        ("conclusions", conclusions, "items"),
        ("table_index", table_index, "tables"),
    ):
        if data is not None and not _items(data, key):
            failures.append(f"{label} 中没有可追踪条目。")
        for item in _items(data, key):
            state = status_of(item)
            if not accepted_status(item):
                failures.append(f"{label}: 条目仍是草稿/待补状态：{state or 'missing'}")
    return {"step": "S5", "name": "结果证据", "status": "PASS" if not failures else "FAIL", "failures": failures}


def check_s6() -> dict[str, Any]:
    failures: list[str] = []
    gate = check_json_file(OUTPUT_DIR / "qa" / "evidence_gate_report.json", failures)
    if isinstance(gate, dict) and str(gate.get("status") or "").upper() != "PASS":
        failures.append("evidence_gate_report.json status 不是 PASS。")
    if isinstance(gate, dict):
        failures.extend(policy_errors(gate))
        input_hashes = gate.get("input_hashes")
        if not isinstance(input_hashes, dict) or not input_hashes:
            failures.append("evidence_gate_report.json 缺少 input_hashes，无法判断报告是否过期。")
        else:
            for path_text, expected_hash in input_hashes.items():
                path = resolve_artifact(path_text)
                if not path.exists():
                    failures.append(f"证据门禁输入已缺失：{normalize_artifact(path_text)}")
                elif sha256_file(path) != str(expected_hash or "").lower():
                    failures.append(f"证据门禁报告已过期，输入发生变化：{normalize_artifact(path_text)}")
    return {"step": "S6", "name": "证据门禁", "status": "PASS" if not failures else "FAIL", "failures": failures}


def check_s7() -> dict[str, Any]:
    sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "paper-formal-writer" / "scripts"))
    from claim_bindings import check_plan, record_errors
    failures: list[str] = []
    check_json_file(OUTPUT_DIR / "plan" / "paper_outline.json", failures)
    writing_plan = check_json_file(OUTPUT_DIR / "plan" / "writing_plan.json", failures)
    authoring_state = check_json_file(OUTPUT_DIR / "context" / "authoring_state.json", failures)
    check_text_file(OUTPUT_DIR / "final_paper_source.md", failures)
    check_text_file(OUTPUT_DIR / "final_paper.docx", failures)
    if isinstance(writing_plan, dict):
        failures.extend(check_plan(writing_plan))
        if str(writing_plan.get("status") or "").upper() != "PASS":
            failures.append("writing_plan.json status 不是 PASS。")
        failures.extend(contract_hash_failures(writing_plan, "writing_plan.json"))
    if isinstance(authoring_state, dict):
        if str(authoring_state.get("status") or "").upper() != "PASS":
            failures.append("authoring_state.json status 不是 PASS。")
        failures.extend(contract_hash_failures(authoring_state, "authoring_state.json"))
        records = authoring_state.get("sections")
        if not isinstance(records, dict) or not records:
            failures.append("authoring_state.json 缺少章节状态。")
        else:
            expected_ids = ["GLOBAL"] if authoring_state.get("mode") == "global" else [
                str(item.get("section_id"))
                for item in (writing_plan.get("sections", []) if isinstance(writing_plan, dict) else [])
                if isinstance(item, dict) and item.get("section_id")
            ]
            for section_id in expected_ids:
                record = records.get(section_id)
                if not isinstance(record, dict) or str(record.get("status") or "").upper() != "PASS":
                    failures.append(f"写作章节 {section_id} 不是 PASS。")
                    continue
                try:
                    path = resolve_authoring_path(record.get("path"))
                except ValueError as exc:
                    failures.append(str(exc))
                    continue
                expected = str(record.get("approved_sha256") or "").strip().lower()
                if not path.is_file() or not expected or sha256_file(path) != expected:
                    failures.append(f"写作章节 {section_id} 在审计后缺失或发生变化。")
                failures.extend(record_errors(BASE_DIR, path, record, writing_plan or {}))
        for label in ("assembled", "final"):
            record = authoring_state.get(label)
            if not isinstance(record, dict) or str(record.get("status") or "").upper() != "PASS":
                failures.append(f"authoring_state.json 中 {label} 不是 PASS。")
                continue
            try:
                path = resolve_authoring_path(record.get("path"))
            except ValueError as exc:
                failures.append(str(exc))
                continue
            expected = str(record.get("sha256") or "").strip().lower()
            if not path.is_file() or not expected or sha256_file(path) != expected:
                failures.append(f"{label} 文稿在审计后缺失或发生变化。")
            failures.extend(record_errors(BASE_DIR, path, record, writing_plan or {}))
        final_record = authoring_state.get("final") or {}
        if str(final_record.get("path") or "").replace("\\", "/") != "paper_output/final_paper_source.md":
            failures.append("正式源稿路径必须是 paper_output/final_paper_source.md。")
    return {"step": "S7", "name": "正式稿", "status": "PASS" if not failures else "FAIL", "failures": failures}


def s7_recovery() -> dict[str, str]:
    state = load_json(OUTPUT_DIR / "context" / "authoring_state.json")
    queue = load_json(OUTPUT_DIR / "qa" / "repair_queue.json")
    issues = queue.get("issues", []) if isinstance(queue, dict) else []
    if isinstance(state, dict) and str(state.get("status") or "").upper() == "BLOCKED":
        return {
            "recommended_skill": "paper-formal-writer",
            "action": "S7 已因同类失败连续出现三次而 BLOCKED；检查证据或要求，必要时由用户改用 Lite，不自动切换版本。",
        }
    if any(isinstance(item, dict) and item.get("strategy") == "micro-repair" for item in issues):
        return {
            "recommended_skill": "paper-micro-unit-generator",
            "action": "只处理 repair_queue.json 中 strategy=micro-repair 的局部问题，写回对应章节后重新运行章节审计。",
        }
    return STEP_RECOVERY["S7"]


def check_s8() -> dict[str, Any]:
    failures: list[str] = []
    scope = "NOT_ACCEPTED"
    report = check_json_file(OUTPUT_DIR / "format_check_report.json", failures)
    if isinstance(report, dict) and str(report.get("status") or "").upper() != "PASS":
        failures.append("format_check_report.json status 不是 PASS。")
    if isinstance(report, dict):
        sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "paper-formal-writer" / "scripts"))
        from paper_scope import acceptance_label, checked_scope, render_delivery_errors
        plan = check_json_file(OUTPUT_DIR / "plan" / "writing_plan.json", failures)
        try:
            mode = checked_scope(plan)["mode"]
            scope = acceptance_label(mode)
            goal = read_goal(BASE_DIR)
            if goal in PAPERS and PAPERS[goal] != scope:
                failures.append(f"指定交付 {goal} 与写作计划 {mode} 不符，请按用户要求核对范围。")
            if str(report.get("status") or "").upper() == "PASS" and (
                report.get("delivery_mode") != mode or report.get("acceptance_scope") != scope
            ):
                failures.append("格式检查范围与当前写作计划不一致，请重新检查。")
            render = report.get("render_qa") or {}
            failures.extend(render_delivery_errors(plan or {}, render))
            if render.get("status") == "PASS":
                pdf = resolve_authoring_path(render.get("pdf"))
                if not pdf.is_file() or sha256_file(pdf) != render.get("pdf_sha256"):
                    failures.append("rendered PDF is missing or changed since format audit")
        except (ValueError, TypeError, AttributeError) as exc:
            failures.append(str(exc))
        input_hashes = report.get("input_hashes")
        if not isinstance(input_hashes, dict) or not input_hashes:
            failures.append("format_check_report.json 缺少 input_hashes，无法判断格式门禁报告是否过期。")
        else:
            if "paper_output/plan/writing_plan.json" not in input_hashes:
                failures.append("缺少写作计划哈希，无法确认格式检查范围。")
            for path_text, expected_hash in input_hashes.items():
                path = resolve_artifact(path_text)
                if not path.exists():
                    failures.append(f"格式门禁输入已缺失：{normalize_artifact(path_text)}")
                elif sha256_file(path) != str(expected_hash or "").lower():
                    failures.append(f"格式门禁报告已过期，输入发生变化：{normalize_artifact(path_text)}")
    return {"step": "S8", "name": "格式门禁", "status": "PASS" if not failures else "FAIL",
            "acceptance_scope": "NOT_ACCEPTED" if failures else scope, "failures": failures}


CHECKERS = {
    "S0": check_s0,
    "S1": check_s1,
    "S2": check_s2,
    "S3": check_s3,
    "S4": check_s4,
    "S5": check_s5,
    "S6": check_s6,
    "S7": check_s7,
    "S8": check_s8,
}


def evaluate(target_step: str) -> dict[str, Any]:
    target_index = STEP_ORDER.index(target_step)
    checked_steps = STEP_ORDER[: target_index + 1]
    step_reports = [CHECKERS[step]() for step in checked_steps]
    failures = [f"{item['step']}: {failure}" for item in step_reports for failure in item["failures"]]
    return {
        "schema_version": "1.0",
        "generated_by": "paper-workflow-orchestrator/scripts/workflow_guard.py",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "target_step": target_step,
        "status": "PASS" if not failures else "FAIL",
        "steps": step_reports,
        "failures": failures,
    }


def evaluate_skill(skill_name: str) -> dict[str, Any]:
    if skill_name == "paper-workflow-orchestrator":
        status_report = evaluate_status()
        return {
            "schema_version": "1.0",
            "generated_by": "paper-workflow-orchestrator/scripts/workflow_guard.py",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "mode": "skill",
            "skill": skill_name,
            "required_step": "ENTRY",
            "target_step": status_report.get("target_step", "S0"),
            "status": "PASS",
            "handoff": "paper-workflow-orchestrator is the entry router; it must remain startable so it can run preflight and recover the current workflow stage.",
            "current_step": status_report.get("current_step", ""),
            "next_step": status_report.get("next_step", "S0"),
            "recommended_skill": status_report.get("recommended_skill", "paper-workflow-orchestrator"),
            "next_action": status_report.get("next_action", "Run preflight_check.py before any downstream skill."),
            "steps": status_report.get("steps", []),
            "failures": status_report.get("failures", []),
        }

    requirement = SKILL_REQUIREMENTS[skill_name]
    report = evaluate(requirement["required_step"])
    report.update(
        {
            "mode": "skill",
            "skill": skill_name,
            "required_step": requirement["required_step"],
            "handoff": requirement["handoff"],
        }
    )
    if report["status"] == "PASS":
        report["next_action"] = f"允许启动 {skill_name}；完成后必须回到 paper-workflow-orchestrator 判断下一步。"
    else:
        report["next_action"] = f"禁止启动 {skill_name}；先补齐 {requirement['required_step']} 及之前的失败项。"
    return report


def staged_status(goal: str) -> dict[str, Any]:
    through = TARGETS.get(goal, "S8")
    deepest_passed = ""
    first_blocked = ""
    # One fresh pass per invocation. Never rehash all earlier stages for each prefix.
    steps = []
    for step in STEP_ORDER[:STEP_ORDER.index(through) + 1]:
        report = CHECKERS[step]()
        steps.append(report)
        if report["status"] == "PASS":
            deepest_passed = step
            continue
        first_blocked = step
        break

    if not first_blocked:
        label = steps[-1].get("acceptance_scope", "UNKNOWN")
        acceptance, action = STOPS.get(goal, (label, f"S0-S8 检查完成，适用范围 {label}。请按此范围复核。"))
        return {
            "schema_version": "1.0",
            "generated_by": "paper-workflow-orchestrator/scripts/workflow_guard.py",
            "generated_at": datetime.now().isoformat(timespec="seconds"),
            "mode": "status",
            "target_step": through,
            "status": "SCOPE_COMPLETE" if goal in STOPS else "COMPLETE",
            "current_step": through,
            "next_step": "",
            "recommended_skill": "",
            "next_action": action,
            "acceptance_scope": acceptance,
            "steps": steps,
            "failures": [],
        }

    guidance = s7_recovery() if first_blocked == "S7" else STEP_RECOVERY[first_blocked]
    return {
        "schema_version": "1.0",
        "generated_by": "paper-workflow-orchestrator/scripts/workflow_guard.py",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "mode": "status",
        "target_step": first_blocked,
        "status": "INCOMPLETE",
        "current_step": deepest_passed,
        "next_step": first_blocked,
        "recommended_skill": guidance["recommended_skill"],
        "next_action": guidance["action"],
        "steps": steps,
        "failures": [f"{first_blocked}: {reason}" for reason in steps[-1]["failures"]],
    }


def evaluate_status(full: bool = False) -> dict[str, Any]:
    from handoff import get_baseline, on_status
    saved = read_goal(BASE_DIR)
    baseline = get_baseline(BASE_DIR)
    quick = baseline and baseline["kind"] == "quick" and not saved and not full
    goal = "" if full else saved
    if quick:
        report = {
            "schema_version": "1.0", "generated_by": "paper-workflow-orchestrator/scripts/workflow_guard.py",
            "generated_at": datetime.now().isoformat(timespec="seconds"), "mode": "status",
            "status": "SCOPE_COMPLETE", "target_step": "QUICK", "current_step": "QUICK",
            "next_step": "", "recommended_skill": "", "steps": [], "failures": [],
            "acceptance_scope": "QUICK_REPLAY_ONLY",
            "next_action": "独立入口已复跑。核对口径与单位后交付，不代表 S6 或论文验收。",
        }
    else:
        report = staged_status(goal)
    report["delivery_scope"] = "quick" if quick else goal or "all-stages"
    report["stop_after"] = "QUICK" if quick else TARGETS.get(goal, "S8")
    if goal == "short-report" and report["next_step"] == "S7":
        report["next_action"] += " 使用 --delivery short-report 并注明用户的范围理由。"
    review = on_status(BASE_DIR, report, baseline, capture=bool(goal) and not full)
    if review:
        report["handoff_review"] = review
        if review["status"] != "CURRENT":
            report["next_action"] = review["message"] + " " + report["next_action"]
            if quick or (goal and goal != "review" and not report["next_step"]):
                report.update(status="REVIEW_REQUIRED", next_step="HANDOFF",
                              recommended_skill="paper-workflow-orchestrator",
                              next_action=review["message"], acceptance_scope="NOT_ACCEPTED",
                              failures=[review["message"]])
                if quick:
                    report["current_step"] = ""
    return report


def write_reports(report: dict[str, Any]) -> None:
    no_links(REPORT_JSON)
    no_links(REPORT_MD)
    REPORT_JSON.parent.mkdir(parents=True, exist_ok=True)
    REPORT_JSON.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    lines = [
        "# Workflow Guard Report",
        "",
        f"- Target step: `{report['target_step']}`",
        f"- Status: `{report['status']}`",
        f"- Generated at: `{report['generated_at']}`",
    ]
    if report.get("skill"):
        lines.extend(
            [
                f"- Skill: `{report['skill']}`",
                f"- Required step: `{report['required_step']}`",
                f"- Handoff: {report['handoff']}",
                f"- Next action: {report['next_action']}",
            ]
        )
    if report.get("mode") == "status":
        lines.extend(
            [
                f"- Scope: `{report.get('delivery_scope')}` through `{report.get('stop_after')}`",
                f"- Current step: `{report.get('current_step', '')}`",
                f"- Next step: `{report.get('next_step', '')}`",
                f"- Recommended skill: `{report.get('recommended_skill', '')}`",
                f"- Next action: {report.get('next_action', '')}",
            ]
        )
    lines.extend(["", "## Steps"])
    for item in report["steps"]:
        lines.append(f"- {item['step']} {item['name']}: `{item['status']}`")
        if item.get("acceptance_scope"):
            lines.append(f"  - Acceptance scope: `{item['acceptance_scope']}`")
        for failure in item["failures"]:
            lines.append(f"  - {failure}")
    REPORT_MD.write_text("\n".join(lines).strip() + "\n", encoding="utf-8")


def main() -> int:
    configure_utf8_stdio()
    parser = argparse.ArgumentParser(description="Check MathModel S0-S8 workflow state.")
    target = parser.add_mutually_exclusive_group(required=True)
    target.add_argument("--step", choices=STEP_ORDER, help="Check all workflow requirements up to this step.")
    target.add_argument("--skill", choices=sorted(SKILL_REQUIREMENTS), help="Check whether this skill may start in the current workflow state.")
    target.add_argument("--status", action="store_true", help="Recover current workflow stage and recommend the next skill/action.")
    parser.add_argument("--full", action="store_true", help="Inspect all stages without changing the saved stopping point.")
    args = parser.parse_args()
    if args.full and not args.status:
        parser.error("--full requires --status")
    try:
        if args.status:
            report = evaluate_status(args.full)
        elif args.skill:
            report = evaluate_skill(args.skill)
        else:
            report = evaluate(args.step)
        write_reports(report)
    except (OSError, ValueError) as exc:
        print(f"[WORKFLOW FAIL] {exc}")
        return 1
    print(f"workflow guard report: {rel(REPORT_JSON)}")
    label = "status" if args.status else (args.skill or args.step)
    if args.status:
        print(f"[WORKFLOW STATUS] {report['status']} scope={report['delivery_scope']} through={report['stop_after']} current={report.get('current_step') or 'NONE'} next={report.get('next_step') or 'DONE'} skill={report.get('recommended_skill') or '-'}")
        print(f" - {report.get('next_action', '')}")
        return 0
    if report["status"] == "PASS":
        print(f"[WORKFLOW PASS] {label}")
        if args.step == "S8":
            print(f" - {report['steps'][-1]['acceptance_scope']}")
        return 0
    print(f"[WORKFLOW FAIL] {label}")
    if report.get("next_action"):
        print(f" - {report['next_action']}")
    for failure in report["failures"][:12]:
        print(f" - {failure}")
    if len(report["failures"]) > 12:
        print(f" - ...{len(report['failures']) - 12} more failures in report.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
