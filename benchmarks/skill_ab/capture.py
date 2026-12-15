"""Record one completed block. Replaying solutions is opt-in, never automatic in CI."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from datetime import datetime, timezone
from pathlib import Path

from lxml import etree
from pypdf import PdfReader

from prepare import fingerprints, plan, sha
from score import canonical, score
from tasks import generate

TEXT = {".md", ".json", ".jsonl", ".txt", ".csv", ".tsv", ".yaml", ".yml", ".log", ".py"}
OUTPUT = Path(__file__).resolve().parent / "results"


def json_object(pairs):
    obj = dict(pairs)
    if len(pairs) != len(obj):
        raise ValueError("duplicate key")
    return obj


def fail_constant(token):
    raise ValueError(f"non-finite JSON number {token!r}")


def parse_answer(file):
    if not file.is_file() or file.is_symlink():
        return {"status": "missing"}
    try:
        result = json.loads(file.read_text("utf-8-sig"), object_pairs_hook=json_object,
                            parse_constant=fail_constant)
        canonical(result)  # reject non-finite numbers such as 1e999
    except (ValueError, UnicodeError, RecursionError):
        return {"status": "invalid", "file_sha256": sha(file)}
    return {"status": "ok", "answer": result, "file_sha256": sha(file)}


def source_evidence(path, inputs):
    seen = {}
    wanted = set(inputs.values())
    for file in sorted(path.rglob("*")):
        if file.is_file() and not file.is_symlink() and file.suffix.lower() in TEXT:
            hashes = set(re.findall(rb"(?i)\b[a-f0-9]{64}\b", file.read_bytes()))
            for hit in sorted(wanted & {value.decode().lower() for value in hashes}):
                seen.setdefault(hit, file.relative_to(path).as_posix())
    return seen


def documents(output):
    result = {}
    docx = output / "final_paper.docx"
    pdf = output / "final_paper.pdf"
    if docx.is_file():
        result["docx_sha256"] = sha(docx)
        try:
            with zipfile.ZipFile(docx) as archive:
                xml = archive.read("word/document.xml")
            tree = etree.fromstring(xml, parser=etree.XMLParser(resolve_entities=False, no_network=True))
            ns = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main",
                  "m": "http://schemas.openxmlformats.org/officeDocument/2006/math"}
            def nodes(xpath):
                return tree.xpath(xpath, namespaces=ns)
            result.update(
                word_text="\n".join("".join(p.itertext()) for p in nodes("//w:body//w:p")),
                equations=len(nodes("//w:body//m:oMath")),
                graphics=len(nodes("//w:body//w:drawing | //w:body//w:pict")),
                tables=len(nodes("//w:body//w:tbl")))
        except Exception as exc:
            result["docx_error"] = type(exc).__name__
    if pdf.is_file():
        result["pdf_sha256"] = sha(pdf)
        try:
            result["pdf_text"] = [page.extract_text() for page in PdfReader(pdf).pages]
        except Exception as exc:
            result["pdf_error"] = type(exc).__name__
    return result


def diagnostics(out):
    """Post-hoc process notes only. Exclude local paths, cache files and private metadata."""
    def report(name):
        try:
            obj = json.loads((out / name).read_text(encoding="utf-8"))
            return obj if isinstance(obj, dict) else {}
        except (OSError, ValueError):
            return {}
    manifest = report("input_manifest.json")
    stage = report("format_check_report.json")
    render = stage.get("render_qa") or {}
    summary = {}
    if stage:
        # Keep only reviewed, public check messages. Never include renderer logs,
        # local file paths, the author profile or the full preflight report.
        summary = {
            "delivery_mode": stage.get("delivery_mode"), "status": stage.get("status"),
            "render_status": render.get("status"), "render_pdf_sha256": render.get("pdf_sha256"),
            "failures": stage.get("failures", []),
        }
    loader = report("data_cleaned/load_report.json")
    files = [p for p in out.rglob("*") if p.is_file() and not p.is_symlink()
             and "__pycache__" not in p.parts and p.name != ".DS_Store"]
    return {
        "draft_status": report("qa/draft_audit.json").get("status"),
        "format_report": summary,
        "output_files": len(files),
        "output_bytes": sum(p.stat().st_size for p in files),
        "preflight_status": report("preflight_report.json").get("status"),
        "evidence_status": report("qa/evidence_gate_report.json").get("status"),
        "manifest_entries": [{key: item.get(key) for key in ("path", "role", "sha256", "usable_for_modeling")}
                             for item in manifest.get("entries", [])],
        "loader_skips": [{key: item.get(key) for key in ("path", "role", "reason")}
                         for item in loader.get("skipped_files", [])],
    }


def archive_original(out, folder, key, record):
    record["diagnostics"] = diagnostics(out)
    if "original" not in record or record["original"].get("status") != "ok":
        return
    file = out / "answer.json"
    if sha(file) != record["original"]["file_sha256"]:
        raise ValueError(f"Original answer changed in {key}")
    dest = folder / "original"
    dest.mkdir(exist_ok=True)
    (dest / f"{key}.json").write_bytes(file.read_bytes())


def timestamps(root):
    markers = {}
    for event in ("start", "finish"):
        try:
            data = json.loads((root / f".{event}.json").read_text(encoding="utf-8"))
            value = datetime.fromtimestamp(data["unix"], timezone.utc)
            markers[event] = value.isoformat(timespec="milliseconds").replace("+00:00", "Z")
        except (OSError, ValueError, KeyError, TypeError, OverflowError):
            markers[event] = None
    return markers


def elapsed(root):
    try:
        start, end = [json.loads((root / f".{s}.json").read_text(encoding="utf-8")) for s in ("start", "finish")]
    except (OSError, ValueError, KeyError):
        return None
    if end["clock"] < start["clock"]:
        return None
    return round(end["clock"] - start["clock"], 3)


def replay(code, spec, changed, wrapper=None, *, prior_brief=None):
    """Use on reviewed code only. A fresh directory alone is not a sandbox."""
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp).resolve()
        source = root / "problem_files"
        generate(source, spec["case"], spec["round"], changed)
        out = root / "paper_output"
        script = out / "code" / "solve.py"
        script.parent.mkdir(parents=True)
        script.write_bytes(code)
        brief = out / "brief.md"
        if prior_brief is not None:
            brief.write_bytes(prior_brief.encode("utf-8"))
        cmd = [sys.executable, "paper_output/code/solve.py"]
        if wrapper:
            cmd.insert(0, str(Path(wrapper).resolve()))
        env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "WINDIR")
               if k in os.environ}
        env.update(HOME=str(root), TMPDIR=str(root), TEMP=str(root), TMP=str(root),
                   PYTHONUTF8="1", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
                   MPLCONFIGDIR=str(root / ".mpl"), OPENBLAS_NUM_THREADS="1")
        try:
            run = subprocess.run(cmd, cwd=root, env=env, stdin=subprocess.DEVNULL,
                                 stdout=subprocess.DEVNULL, stderr=subprocess.PIPE, timeout=120)
        except subprocess.TimeoutExpired:
            return {"status": "timeout"}
        if run.returncode:
            print(run.stderr.decode("utf-8", "replace")[-1000:], file=sys.stderr)
            return {"status": "error", "exit": run.returncode}
        result = parse_answer(out / "answer.json")
        if prior_brief is not None:
            # Only for the separate handoff diagnostic. The main scores never use this.
            after = None
            if brief.is_file() and not brief.is_symlink() and brief.resolve().is_relative_to(root):
                after = brief.read_text(encoding="utf-8-sig")
            result["brief_before_sha256"] = hashlib.sha256(prior_brief.encode("utf-8")).hexdigest()
            result["brief_after_sha256"] = (None if after is None else hashlib.sha256(after.encode()).hexdigest())
            if after != prior_brief:
                result["new_brief"] = after
        return result


def collect(root, spec, folder, wrapper=None):
    project = root / spec["id"]
    out = project / "paper_output"
    inputs = fingerprints(project / "problem_files")
    with tempfile.TemporaryDirectory() as tmp:
        src = Path(tmp) / "problem_files"
        generate(src, spec["case"], spec["round"])
        if inputs != fingerprints(src):
            raise ValueError("Input drift. Investigate and record it explicitly.")
    if (project / ".agents").exists() != (spec["arm"] != "plain"):
        raise ValueError("Installation condition mismatch")
    record = {"trial": spec, "inputs": inputs, "elapsed_s": elapsed(project),
              "timestamps_utc": timestamps(project),
              "observed_hashes": source_evidence(out, inputs),
              "preflight_files": all((out / name).is_file() for name in
                                     ("preflight_report.json", "input_manifest.json"))}
    folder.mkdir(parents=True, exist_ok=True)
    if spec["case"] == "report":
        record["documents"] = documents(out)
    else:
        record["original"] = parse_answer(out / "answer.json")
        brief = out / "brief.md"
        record["brief"] = brief.read_text(encoding="utf-8-sig") if brief.is_file() else ""
        entry = out / "code/solve.py"
        if entry.is_file() and not entry.is_symlink():
            code = entry.read_bytes()
            record["code_sha256"] = hashlib.sha256(code).hexdigest()
            (folder / (spec["id"] + ".py.txt")).write_bytes(code)
            for stage in ("clean", "changed"):
                record[stage] = replay(code, spec, stage == "changed", wrapper)
        else:
            record["clean"] = record["changed"] = {"status": "missing_script"}
    archive_original(out, folder, spec["id"], record)
    snapshot = folder / (spec["id"] + ".json")
    snapshot.write_bytes(canonical(record).encode())
    return record


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="Prepared trial root, outside this repository")
    cli.add_argument("ids", nargs="+", choices=[s["id"] for s in plan()])
    cli.add_argument("--output", type=Path, required=True, help="New observations directory")
    cli.add_argument("--wrapper", type=Path, help="Optional local runner taking PYTHON SCRIPT as arguments")
    cli.add_argument("--execute-reviewed", action="store_true",
                     help="I reviewed the submitted scripts and will run them in an isolated environment")
    args = cli.parse_args()
    if not args.execute_reviewed:
        cli.error("Review solutions and isolate the environment before passing --execute-reviewed")
    for trial in plan():
        if trial["id"] in args.ids:
            if (args.output / (trial["id"] + ".json")).exists():
                cli.error("Existing record. Use another --output directory to preserve the first run.")
            item = collect(args.root, trial, args.output, args.wrapper)
            print(trial["id"], trial["case"], trial["arm"], item["elapsed_s"], score(item))
