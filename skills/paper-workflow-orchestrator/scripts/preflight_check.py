"""Preflight check for MathModel Skill.

This script guards the staged S0–S8 workflow.
It produces an "input asset health report" and an exit code that downstream
agents must check before generating any paper content.

Design notes (per Codex review v2):
- Dependency checks are *triggered by file types present*, not a fixed list.
- We actually open candidate documents (PDF/DOCX/XLSX/CSV) instead of trusting
  file extensions.
- A lone .doc file does NOT count as an extractable problem document.
- PDFs: extract first 5 pages, escalate to 20 if zero chars; warn when char
  count is suspiciously low (< 200).
- Suspicious result template files (result*.xlsx / 结果*.xlsx) are flagged.
- A stale paper_output/final_paper.docx is a warning, not a failure.
- Exit code 0 only when no errors. Status string mirrors exit code.
- ASCII-only stdout (no emoji) to avoid Windows GBK issues.
- Writes JSON report to paper_output/preflight_report.json.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from datetime import datetime
from importlib import import_module
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent))
from installation import InstallError, inside, installation_errors, scan_installations
from delivery_scope import TARGETS, set_goal

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'data-cleaning-and-visualization/scripts'))
from tabular_inputs import inspect_table, inspect_tabular_text

DOC_EXTS = {".pdf", ".docx", ".md", ".txt"}
LEGACY_DOC_EXTS = {".doc"}
DATA_EXTS = {".xlsx", ".xls", ".csv", ".tsv", ".json"}
SUSPICIOUS_NAME_HINTS = ("result", "结果", "submit", "提交")
EXPECTED_EDITION = "standard"

DEP_IMPORT_TO_PACKAGE = {
    "pypdf": "pypdf",
    "docx": "python-docx",
    "openpyxl": "openpyxl",
    "xlrd": "xlrd",
    "pandas": "pandas",
}


def configure_utf8_stdio() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def safe_import(module_name: str):
    try:
        return import_module(module_name)
    except Exception:
        return None


def list_problem_files(root: Path) -> list[Path]:
    pf = root / "problem_files"
    if not pf.exists() or not pf.is_dir():
        return []
    return sorted(p for p in pf.rglob("*") if p.is_file())


def rel_path(path: Path, root: Path) -> str:
    try:
        return path.resolve().relative_to(root.resolve()).as_posix()
    except Exception:
        return path.as_posix()


def sha256_file(path: Path) -> str:
    if not path.exists() or not path.is_file():
        return ""
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def detect_mathmodel_installations(root: Path) -> list[dict[str, Any]]:
    return scan_installations(root)


def is_suspicious_name(name: str) -> bool:
    lowered = name.lower()
    return any(hint in lowered for hint in SUSPICIOUS_NAME_HINTS)


def inspect_pdf(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "path": path.as_posix(),
        "ext": ".pdf",
        "extractable": False,
        "char_count": 0,
        "pages_sampled": 0,
        "warnings": [],
        "errors": [],
    }
    pypdf = safe_import("pypdf")
    if pypdf is None:
        info["errors"].append(
            "依赖缺失：pypdf。请运行 `pip install pypdf`（import 名也是 pypdf）。"
        )
        return info
    try:
        reader = pypdf.PdfReader(str(path))
    except Exception as exc:
        info["errors"].append(f"无法打开 PDF：{type(exc).__name__}: {exc}")
        return info
    total_pages = len(reader.pages)
    info["total_pages"] = total_pages
    first_pass_limit = min(5, total_pages)
    text_chars = 0
    for i in range(first_pass_limit):
        try:
            text_chars += len(reader.pages[i].extract_text() or "")
        except Exception:
            pass
    info["pages_sampled"] = first_pass_limit
    if text_chars == 0 and total_pages > first_pass_limit:
        deeper_limit = min(20, total_pages)
        for i in range(first_pass_limit, deeper_limit):
            try:
                text_chars += len(reader.pages[i].extract_text() or "")
            except Exception:
                pass
        info["pages_sampled"] = deeper_limit
    info["char_count"] = text_chars
    if text_chars == 0:
        info["warnings"].append(
            "未抽出任何文本，可能是扫描版 PDF；需 OCR 或手动转录为 docx/md。"
        )
    elif text_chars < 200:
        info["warnings"].append(
            f"仅抽出 {text_chars} 个字符，文本量很少，请确认题面是否完整。"
        )
    else:
        info["extractable"] = True
    return info


def inspect_docx(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "path": path.as_posix(),
        "ext": ".docx",
        "extractable": False,
        "paragraphs": 0,
        "char_count": 0,
        "warnings": [],
        "errors": [],
    }
    docx_mod = safe_import("docx")
    if docx_mod is None:
        info["errors"].append(
            "依赖缺失：python-docx。请运行 `pip install python-docx`（import 名是 docx）。"
        )
        return info
    try:
        document = docx_mod.Document(str(path))
    except Exception as exc:
        info["errors"].append(f"无法打开 DOCX：{type(exc).__name__}: {exc}")
        return info
    paragraphs = list(document.paragraphs)
    info["paragraphs"] = len(paragraphs)
    chars = sum(len(p.text) for p in paragraphs)
    info["char_count"] = chars
    if chars == 0:
        info["warnings"].append("DOCX 段落总字符数为 0，文档可能为空。")
    else:
        info["extractable"] = True
    return info


def inspect_text_file(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "path": path.as_posix(),
        "ext": path.suffix.lower(),
        "extractable": False,
        "char_count": 0,
        "warnings": [],
        "errors": [],
    }
    for encoding in ("utf-8-sig", "utf-8", "gbk", "gb18030"):
        try:
            text = path.read_text(encoding=encoding)
            info["encoding"] = encoding
            info["char_count"] = len(text)
            info["extractable"] = len(text) > 0
            if len(text) == 0:
                info["warnings"].append("文件为空。")
            return info
        except Exception:
            continue
    info["errors"].append("无法以 utf-8 / gbk 等常见编码读取文件。")
    return info


def inspect_legacy_doc(path: Path) -> dict[str, Any]:
    return {
        "path": path.as_posix(),
        "ext": ".doc",
        "extractable": False,
        "warnings": [
            "老 .doc 格式无法可靠解析；请另存为 .docx 或 .pdf 后再放入 problem_files/。"
        ],
        "errors": [],
    }


def inspect_json(path: Path) -> dict[str, Any]:
    info: dict[str, Any] = {
        "path": path.as_posix(),
        "ext": ".json",
        "readable": False,
        "warnings": [],
        "errors": [],
    }
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        info["readable"] = True
        if isinstance(data, list):
            info["top_level"] = f"list[len={len(data)}]"
        elif isinstance(data, dict):
            info["top_level"] = f"dict[keys={list(data.keys())[:8]}]"
        else:
            info["top_level"] = type(data).__name__
    except Exception as exc:
        info["errors"].append(f"JSON 解析失败：{type(exc).__name__}: {exc}")
    return info


def classify_and_inspect(files: list[Path]) -> tuple[list[dict], list[dict], list[str]]:
    doc_candidates: list[dict] = []
    data_candidates: list[dict] = []
    suspicious: list[str] = []
    text_tables = []
    for p in files:
        ext = p.suffix.lower()
        if is_suspicious_name(p.name) and ext in DATA_EXTS:
            suspicious.append(p.as_posix())
        if ext == ".pdf":
            doc_candidates.append(inspect_pdf(p))
        elif ext == ".docx":
            doc_candidates.append(inspect_docx(p))
        elif ext in {".md", ".txt"}:
            candidate = inspect_tabular_text(p) if ext == ".txt" else None
            if candidate is None:
                doc_candidates.append(inspect_text_file(p))
            elif is_suspicious_name(p.name):
                suspicious.append(p.as_posix())
                data_candidates.append(candidate)
            else:
                text_tables.append(candidate)
        elif ext in LEGACY_DOC_EXTS:
            doc_candidates.append(inspect_legacy_doc(p))
        elif ext in {".xlsx", ".xls", ".csv", ".tsv"}:
            data_candidates.append(inspect_table(p))
        elif ext == ".json":
            data_candidates.append(inspect_json(p))
    # Do not reinterpret a lone TXT problem statement as a dataset.
    if any(doc.get("extractable") for doc in doc_candidates):
        data_candidates.extend(text_tables)
    else:
        for table in text_tables:
            doc = inspect_text_file(Path(table["path"]))
            doc["warnings"].append("TXT 可能是表格，未发现独立题面。请核实用途。")
            doc_candidates.append(doc)
    return doc_candidates, data_candidates, suspicious


def _by_resolved_path(items: list[dict]) -> dict[Path, dict]:
    result: dict[Path, dict] = {}
    for item in items:
        try:
            result[Path(str(item.get("path", ""))).resolve()] = item
        except Exception:
            continue
    return result


def build_input_manifest(
    root: Path,
    files: list[Path],
    doc_candidates: list[dict],
    data_candidates: list[dict],
    suspicious: list[str],
) -> dict[str, Any]:
    doc_by_path = _by_resolved_path(doc_candidates)
    data_by_path = _by_resolved_path(data_candidates)
    suspicious_set = {Path(item).resolve() for item in suspicious}
    entries: list[dict[str, Any]] = []

    for path in files:
        resolved = path.resolve()
        ext = path.suffix.lower()
        info = doc_by_path.get(resolved) or data_by_path.get(resolved) or {}
        warnings = list(info.get("warnings", []) or [])
        errors = list(info.get("errors", []) or [])
        role = "unsupported"
        confidence = 0.2
        usable_for_modeling = False
        requires_user_confirmation = False

        if resolved in suspicious_set:
            role = "result_template"
            confidence = 0.95
            warnings.append("文件名疑似结果提交模板，不可当作原始建模数据。")
        elif resolved in doc_by_path and ext in DOC_EXTS:
            role = "problem_statement" if info.get("extractable") else "problem_statement_unreadable"
            confidence = 0.85 if info.get("extractable") else 0.55
            requires_user_confirmation = not bool(info.get("extractable"))
        elif ext in LEGACY_DOC_EXTS:
            role = "problem_statement_unreadable"
            confidence = 0.75
            requires_user_confirmation = True
        elif resolved in data_by_path:
            role = "raw_data" if info.get("readable") else "raw_data_unreadable"
            confidence = 0.8 if info.get("readable") else 0.45
            usable_for_modeling = bool(info.get("readable"))
            requires_user_confirmation = not bool(info.get("readable"))
        else:
            warnings.append("不属于当前自动识别的题面或数据格式，需要人工确认用途。")
            requires_user_confirmation = True

        entry: dict[str, Any] = {
            "path": rel_path(path, root),
            "ext": ext,
            "bytes": path.stat().st_size,
            "sha256": sha256_file(path),
            "role": role,
            "role_confidence": confidence,
            "usable_for_modeling": usable_for_modeling,
            "requires_user_confirmation": requires_user_confirmation,
            "warnings": warnings,
            "errors": errors,
        }
        for key in (
            "extractable",
            "char_count",
            "paragraphs",
            "readable",
            "sheets",
            "encoding",
            "sep",
            "sample_cols",
            "rows_sampled",
            "top_level",
        ):
            if key in info:
                entry[key] = info[key]
        entries.append(entry)

    role_counts: dict[str, int] = {}
    for entry in entries:
        role_counts[entry["role"]] = role_counts.get(entry["role"], 0) + 1

    return {
        "schema_version": "1.0",
        "generated_by": "paper-workflow-orchestrator/scripts/preflight_check.py",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "root": root.as_posix(),
        "entries": entries,
        "summary": {
            "file_count": len(entries),
            "role_counts": role_counts,
            "problem_statement_count": role_counts.get("problem_statement", 0),
            "raw_data_count": role_counts.get("raw_data", 0),
            "result_template_count": role_counts.get("result_template", 0),
            "requires_user_confirmation": any(item["requires_user_confirmation"] for item in entries),
        },
    }


def collect_dep_status(doc_candidates: list[dict], data_candidates: list[dict]) -> dict[str, Any]:
    needed: set[str] = set()
    for info in doc_candidates:
        ext = info.get("ext")
        if ext == ".pdf":
            needed.add("pypdf")
        elif ext == ".docx":
            needed.add("docx")
    for info in data_candidates:
        ext = info.get("ext")
        if ext == ".xlsx":
            needed.add("openpyxl")
        elif ext == ".xls":
            needed.add("xlrd")
        elif ext in {".csv", ".tsv", ".txt"}:
            needed.add("pandas")
    missing: list[str] = []
    present: list[str] = []
    for mod in sorted(needed):
        if safe_import(mod) is None:
            missing.append(f"{DEP_IMPORT_TO_PACKAGE.get(mod, mod)} (import {mod})")
        else:
            present.append(mod)
    return {"required": sorted(needed), "missing": missing, "present": present}


def evaluate(root: Path) -> dict[str, Any]:
    errors: list[str] = []
    warnings: list[str] = []
    pf_dir = root / "problem_files"
    pf_exists = pf_dir.exists() and pf_dir.is_dir()
    files = list_problem_files(root) if pf_exists else []
    try:
        installations = detect_mathmodel_installations(root)
    except (InstallError, OSError) as exc:
        installations = []
        errors.append(str(exc))
    marker = json.loads((Path(__file__).resolve().parents[1] / "MATHMODEL_EDITION.json").read_text(encoding="utf-8"))
    errors.extend(installation_errors(root, marker["version"]))
    editions = sorted({item["edition"] for item in installations})

    if len(editions) > 1:
        errors.append(f"检测到 MathModel Skill 混装：{', '.join(editions)}。一个项目只能安装一个版本。")
    elif editions and editions != [EXPECTED_EDITION]:
        errors.append(f"当前入口是 Standard，但项目中检测到 {editions[0]} 安装。请移除其他版本后重试。")
    marker_errors = [item for item in installations if item.get("marker_error")]
    for item in marker_errors:
        errors.append(f"Edition marker 无法读取：{item['marker']} ({item['marker_error']})")
    versions = sorted({item["version"] for item in installations if item["edition"] == EXPECTED_EDITION})
    if len(versions) > 1:
        warnings.append(f"检测到多个 Standard 安装版本：{', '.join(versions)}。建议只保留当前版本。")

    if not pf_exists:
        errors.append("缺少 problem_files/ 目录。请创建并放入题面 PDF/Word 和数据附件。")
    elif not files:
        errors.append("problem_files/ 为空。请放入题面（PDF/DOCX/MD/TXT）与数据附件。")

    doc_candidates, data_candidates, suspicious = classify_and_inspect(files)

    extractable_docs = [d for d in doc_candidates if d.get("extractable")]
    if files and not extractable_docs:
        errors.append(
            "problem_files/ 中没有可解析的题面文档。需要 .pdf / .docx / .md / .txt 之一，"
            "且能成功抽取到文本。"
        )

    # surface per-file errors into top-level errors
    for info in doc_candidates + data_candidates:
        for e in info.get("errors", []) or []:
            errors.append(f"{info['path']}: {e}")
        for w in info.get("warnings", []) or []:
            warnings.append(f"{info['path']}: {w}")

    deps = collect_dep_status(doc_candidates, data_candidates)
    if deps["missing"]:
        for m in deps["missing"]:
            errors.append(f"缺少依赖：{m}")

    if suspicious:
        for s in suspicious:
            warnings.append(
                f"{s}: 文件名疑似结果模板（含 result/结果/submit/提交），不可当作原始数据使用。"
            )

    stale_docx = root / "paper_output" / "final_paper.docx"
    stale = stale_docx.exists()
    if stale:
        warnings.append(
            f"{stale_docx.as_posix()}: 检测到旧的 final_paper.docx；如属历史产物建议归档或删除，"
            "以免误导 Agent 认为流程已完成。"
        )

    input_manifest = build_input_manifest(root, files, doc_candidates, data_candidates, suspicious)
    status = "PASS" if not errors else "FAIL"
    return {
        "schema_version": "1.0",
        "generated_by": "paper-workflow-orchestrator/scripts/preflight_check.py",
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "status": status,
        "root": root.as_posix(),
        "problem_files": {
            "exists": pf_exists,
            "non_empty": bool(files),
            "file_count": len(files),
            "doc_candidates": doc_candidates,
            "data_candidates": data_candidates,
            "suspicious_template_files": suspicious,
        },
        "deps": deps,
        "mathmodel_installation": {
            "expected_edition": EXPECTED_EDITION,
            "detected_editions": editions,
            "installations": installations,
        },
        "stale_output": {"final_paper_docx_exists": stale},
        "input_manifest": {
            "path": "paper_output/input_manifest.json",
            "summary": input_manifest["summary"],
        },
        "_input_manifest_payload": input_manifest,
        "errors": errors,
        "warnings": warnings,
    }


def write_report(report: dict[str, Any], root: Path) -> Path:
    out_dir = inside(root, "paper_output")
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = report.pop("_input_manifest_payload", None)
    if isinstance(manifest, dict):
        # A status check must not invalidate the entire run for a clock tick.
        # Always inspect inputs again; retain the exact old bytes only on equality.
        path = inside(root, "paper_output/input_manifest.json")
        try:
            previous = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            previous = None
        # Compare before replacing the manifest, including on failed preflights.
        from handoff import before_refresh
        review = before_refresh(root, previous, manifest)
        if review:
            report["handoff_review"] = review
            if review["status"] != "CURRENT":
                report["warnings"].insert(0, review["message"])
        if (not isinstance(previous, dict) or not previous.get("generated_at")
                or previous != {**manifest, "generated_at": previous["generated_at"]}):
            path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    out_file = inside(root, "paper_output/preflight_report.json")
    out_file.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    return out_file


def main() -> int:
    configure_utf8_stdio()
    root = Path.cwd().resolve()
    parser = argparse.ArgumentParser(description="Check project inputs and optionally set a stopping point.")
    parser.add_argument("--scope", choices=TARGETS, help="Persist this delivery goal. Omit to keep the current goal.")
    args = parser.parse_args()
    try:
        if args.scope:
            set_goal(root, args.scope)
            print(f"[SCOPE] {args.scope} → {TARGETS[args.scope]}")
        report = evaluate(root)
        out_file = write_report(report, root)
    except (OSError, ValueError) as exc:
        print(f"[PRECHECK FAIL] {exc}")
        return 1

    if report["status"] == "PASS":
        print("[PRECHECK PASS]")
        print(f"  Report: {out_file.relative_to(root).as_posix()}")
        for w in report["warnings"][:8]:
            print(f"  [warn] {w}")
        rest = len(report["warnings"]) - 8
        if rest > 0:
            print(f"  [warn] ...另有 {rest} 条警告，详见报告。")
        return 0

    print("[PRECHECK FAIL]")
    print(f"  Report: {out_file.relative_to(root).as_posix()}")
    for e in report["errors"][:12]:
        print(f"  - {e}")
    rest = len(report["errors"]) - 12
    if rest > 0:
        print(f"  - ...另有 {rest} 条错误，详见报告。")
    print()
    print("修复后请重新运行本脚本。在 [PRECHECK PASS] 出现前，禁止生成论文内容。")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
