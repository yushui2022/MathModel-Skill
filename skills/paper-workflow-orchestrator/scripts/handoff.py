"""Track local handoffs. Only 'run' executes an explicitly named, reviewed Python entry."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path
from uuid import uuid4

from handoff_report import (
    META,
    METRICS,
    OUT,
    compare,
    inputs,
    read_facts,
    references,
    render,
    show,
    snapshot,
)
from installation import (
    atomic_json,
    inside,
    installation_errors,
    load,
    rel_name,
    sha256,
)

BASE = META + "baseline.json"
REVIEW = META + "review.json"
CANDIDATE = META + "candidate.json"
FORMAL = OUT + "code/modeling/run_modeling.py"


def digest(obj: dict) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, ensure_ascii=False, allow_nan=False).encode()).hexdigest()


def output(name: str, suffix: str = "") -> str:
    rel_name(name)
    if (not name.startswith(OUT) or name.casefold().startswith(META) or not name.lower().endswith(suffix)
            or any(c in name for c in "\r\n")):
        raise ValueError(f"请在 {OUT} 内指定交付文件 {name}")
    return name


def write(root: Path, name: str, data: bytes, *, create_only=False):
    path = inside(root, name)
    path.parent.mkdir(exist_ok=True, parents=True)
    if path.exists() and path.read_bytes() == data:
        return
    if create_only:
        with path.open("xb") as handle:
            handle.write(data)
        return
    temp = path.with_name(f".{path.name}.{uuid4().hex}.tmp")
    try:
        with temp.open("xb") as handle:
            handle.write(data)
        os.replace(temp, path)
    finally:
        temp.unlink(missing_ok=True)


def save(root: Path, name: str, data: dict):
    path = inside(root, name)
    path.parent.mkdir(exist_ok=True, parents=True)
    atomic_json(path, data)


def get_baseline(root: Path) -> dict | None:
    path = inside(root, BASE)
    if not path.exists():
        return None
    state = load(path)
    if (state.get("kind") not in ("quick", "standard", "manual", "legacy")
            or state.get("fingerprint") != digest({k: v for k, v in state.items() if k != "fingerprint"})):
        raise ValueError("交接记录损坏。请核对备份，不自动覆盖。")
    return state


def baseline(root: Path, data: dict, kind: str, note="", old=None) -> dict:
    if old:
        if not note.strip():
            raise ValueError("先复核变更和人工改稿，再用 --reviewed 记录结论。")
        archive = META + "history/" + old["fingerprint"] + "/"
        for file in ("baseline.json", "review.json", "REVIEW.md"):
            prior = inside(root, META + file)
            if prior.is_file():
                write(root, archive + file, prior.read_bytes(), create_only=True)
    data.update(kind=kind, reviewed=note.strip(), previous=old["fingerprint"] if old else "")
    data["fingerprint"] = digest(data)
    write(root, META + "HANDOFF.md", render(data).encode())
    save(root, BASE, data)
    return data


def old_inputs(manifest) -> dict:
    if not isinstance(manifest, dict) or not isinstance(manifest.get("entries"), list):
        return {}
    return {row["path"]: row["sha256"] for row in manifest["entries"]
            if isinstance(row, dict) and row.get("path") and row.get("sha256")}


def candidate_for(root: Path, old: dict, live: dict) -> dict | None:
    """A previous candidate cannot serve a newer input, script, baseline or output."""
    path = inside(root, CANDIDATE)
    if not path.exists():
        return None
    data = load(path)
    if data.get("failed") and data.get("base") == old["fingerprint"] and data.get("raw") == live["raw"]:
        live["issues"].append("最近一次独立复跑未成功，请检查脚本和输出后重试。")
        return None
    if (data.get("base") != old["fingerprint"] or data.get("raw") != live["raw"]
            or data.get("code") != live["artifacts"].get(data.get("entry"))):
        return None
    directory = META + "revisions/" + digest({k: v for k, v in data.items() if k != "directory"})[:20]
    if data.get("directory") != directory or data.get("result") not in data.get("outputs", {}):
        raise ValueError("候选目录无效。")
    folder = inside(root, directory)
    for name, checksum in data["outputs"].items():
        path = inside(folder, output(name))
        if not path.is_file() or sha256(path) != checksum:
            live["issues"].append(f"候选文件已改变，请重新运行 {name}")
            return None
    return {**data, "facts": read_facts(folder, output(data["result"], ".json"))}


def review(root: Path, old: dict, live: dict | None = None) -> dict:
    if live is None:
        live = snapshot(root, old["result"], old["entry"])
    candidate = candidate_for(root, old, live)
    report = compare(old, live, candidate)
    report["baseline"] = old["fingerprint"]
    if report["status"] == "CURRENT" and not inside(root, REVIEW).exists():
        return {"status": "CURRENT", "message": report["action"]}
    hits, proposals = references(root, report, old)
    report.update(hits=hits, proposals=[])
    for name, data in proposals.items():
        new = candidate["directory"] + "/suggestions/" + hashlib.sha256(data).hexdigest()[:12] + "/" + name
        write(root, new, data, create_only=True)
        report["proposals"].append(new)
    write(root, META + "REVIEW.md", render(old, report).encode())
    save(root, REVIEW, report)
    message = report["action"]
    if report["status"] != "CURRENT":
        message += f" 详见 {META}REVIEW.md。"
    return {"status": report["status"], "inputs": report["inputs"], "message": message,
            "report": REVIEW, "needs_recompute": report["needs_recompute"]}


def before_refresh(root: Path, previous, manifest) -> dict | None:
    old = get_baseline(root)
    prior = old_inputs(previous)
    if not old and prior and prior != old_inputs(manifest):
        # For older projects only the old inputs can be authenticated at this point.
        old = baseline(root, snapshot(root, raw=prior), "legacy")
    if old:
        return review(root, old)
    return None


def on_status(root: Path, report: dict, old: dict | None, *, capture: bool) -> dict | None:
    if old:
        return review(root, old)
    if capture and not report["next_step"] and report["current_step"] in ("S6", "S8"):
        state = snapshot(root, METRICS, FORMAL)
        if state["issues"]:
            raise ValueError("; ".join(state["issues"]))
        baseline(root, state, "standard")
        return {"status": "CURRENT", "message": f"已登记 {META}HANDOFF.md。"}
    return None


def check_install(root: Path):
    version = load(Path(__file__).resolve().parents[1] / "MATHMODEL_EDITION.json")["version"]
    errors = installation_errors(root, version)
    if errors:
        raise ValueError("; ".join(errors))


def clean_run(root: Path, raw: dict, entry: str, outputs: list[str], timeout: int) -> dict:
    """Copy only the entry and raw inputs. This is a clean directory, not a sandbox."""
    source = inside(root, entry)
    code_hash = sha256(source)
    with tempfile.TemporaryDirectory(prefix="mm-replay-") as scratch:
        work = Path(scratch).resolve()
        for name, expected in {**raw, entry: code_hash}.items():
            data = inside(root, name).read_bytes()
            if hashlib.sha256(data).hexdigest() != expected:
                raise ValueError(f"复制时文件已变化 {name}")
            write(work, name, data, create_only=True)
        for name in outputs:
            inside(work, name).parent.mkdir(exist_ok=True, parents=True)
        subprocess.run([sys.executable, "-I", "-B", entry], cwd=work, check=True, timeout=timeout,
                       stdin=subprocess.DEVNULL)
        if inputs(work) != raw or inputs(root) != raw or sha256(source) != code_hash or sha256(inside(work, entry)) != code_hash:
            raise ValueError("运行期间原件或入口已变化，拒绝登记。")
        values = read_facts(work, outputs[0])
        if not values:
            raise ValueError("独立重算缺少指标。")
        material = {}
        for name in outputs:
            path = inside(work, name)
            if not path.is_file() or not path.stat().st_size or path.stat().st_nlink != 1:
                raise ValueError(f"重算输出缺失、为空或具有硬链接 {name}")
            material[name] = path.read_bytes()
        return material


def stage(root: Path, old: dict, state: dict, material: dict):
    data = {"base": old["fingerprint"], "raw": state["raw"], "entry": state["entry"],
            "code": state["artifacts"][state["entry"]], "result": state["result"],
            "outputs": {k: hashlib.sha256(v).hexdigest() for k, v in material.items()}}
    directory = META + "revisions/" + digest(data)[:20]
    for name, contents in material.items():
        write(root, directory + "/" + name, contents, create_only=True)
    save(root, CANDIDATE, {**data, "directory": directory})


def display(root: Path, summary: dict) -> int:
    print(f"[{summary['status']}] {summary['message']}")
    if summary["status"] == "CURRENT":
        return 0
    report = load(inside(root, REVIEW))
    for row in report["values"][:8]:
        print(f"  {row['key']}  {show(row['before'])} → {show(row['after'])}")
    if report["candidate"]:
        print("  候选目录", report["candidate"]["directory"])
    for name, item in report["impacted"].items():
        if item["role"] in ("doc", "table", "figure"):
            print(f"  待核对 {name} ({item['edit']})")
    return 1


def execute(root: Path, args) -> int:
    check_install(root)
    old = get_baseline(root)
    if args.action == "check":
        if not old:
            raise ValueError("没有交接记录。先核对项目来源，用 record 登记或用 run 独立复跑。")
        return display(root, review(root, old))
    raw = inputs(root)
    if not raw:
        raise ValueError("缺少 problem_files/ 原件。")
    manifest = inside(root, OUT + "input_manifest.json")
    previous = old_inputs(load(manifest)) if manifest.exists() else {}
    entry = args.entry or (old or {}).get("entry", "")
    result = args.result or (old or {}).get("result", "")
    if entry:
        output(entry, ".py")
        if not inside(root, entry).is_file():
            raise ValueError(f"缺少入口 {entry}")
    if result:
        output(result, ".json")
    if args.action == "record":
        if old and old["kind"] == "quick" and not args.result:
            raise ValueError("快速交付请用 run 独立复跑。改为正式交接时显式指定新结果。")
        if manifest.exists() and previous != raw:
            raise ValueError("清单与原件不符，请先预检并复核来源。")
        state = snapshot(root, result, entry, raw=raw)
        review_only = old and not old["result"] and not state["result"]
        if (not state["facts"] and not review_only) or state["issues"]:
            raise ValueError("请指定可核对的 --result JSON。" + " ".join(state["issues"]))
        if old:
            summary = review(root, old)
            if not args.reviewed.strip():
                if result != old["result"] or entry != old["entry"]:
                    raise ValueError("变更交接入口或结果时请先核对并用 --reviewed 记录结论。")
                return display(root, summary)
        current = baseline(root, state, "manual", args.reviewed, old)
    else:
        # Never use a stored entry to execute code. Require the caller to name it each time.
        also = [output(n) for n in args.also]
        if old and old.get("also") and old["also"] != also:
            raise ValueError("请保留上次的 --also 附属产物列表，见 HANDOFF.md。")
        names = [result, *also]
        if len({n.casefold() for n in [entry, *names]}) != len(names) + 1:
            raise ValueError("入口和所有输出必须是不同文件。")
        if not old and previous and previous != raw:
            old = baseline(root, snapshot(root, result, entry, raw=previous), "legacy")
        if old and old["result"] and old["result"] != result:
            raise ValueError("比较结果文件与交接记录不一致，请先核对路径。")
        # Inspect existing files before creating anything in a fresh project.
        if old:
            review(root, old)
        else:
            snapshot(root, raw=raw)
        try:
            material = clean_run(root, raw, entry, names, args.timeout)
        except (OSError, ValueError, subprocess.SubprocessError, RecursionError):
            if old:
                save(root, CANDIDATE, {"base": old["fingerprint"], "raw": raw, "failed": True})
                review(root, old)
            raise
        differs = [n for n in names if not inside(root, n).is_file() or inside(root, n).read_bytes() != material[n]]
        if not old:
            existing = [n for n in differs if inside(root, n).exists()]
            if existing:
                raise ValueError(f"现有交付与独立复跑不符，保留原件。请先 record 登记已有版本 {existing}")
            for name in differs:
                write(root, name, material[name], create_only=True)
        state = snapshot(root, result, entry, raw=raw)
        state["also"] = also
        if old and (differs or (not args.reviewed.strip() and compare(old, state)["status"] != "CURRENT")):
            stage(root, old, state, material)
            return display(root, review(root, old, state))
        if state["issues"]:
            raise ValueError("; ".join(state["issues"]))
        if old and not args.reviewed.strip():
            if entry != old["entry"]:
                raise ValueError("请先核对入口变更，再用 --reviewed 记录。")
            if inside(root, CANDIDATE).exists():
                save(root, CANDIDATE, {"base": ""})
            return display(root, review(root, old, state))
        current = baseline(root, state, "quick", args.reviewed, old)
    print(f"[{current['kind']}] {META}HANDOFF.md")
    if old:
        return display(root, review(root, current))
    return 0


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(required=True, dest="action")
    sub.add_parser("check", help="Compare the current project with the last reviewed version. Never execute project code.")
    run = sub.add_parser("run", help="Run one trusted standalone Python entry in a clean copy. Not a security sandbox.")
    record = sub.add_parser("record", help="Record reviewed project files without running code. Does not grant any gate.")
    for cmd in (record, run):
        cmd.add_argument("--entry", required=cmd is run, help="Project-relative Python script under paper_output/.")
        cmd.add_argument("--result", required=cmd is run, help="Reproducible JSON under paper_output/.")
        cmd.add_argument("--reviewed", default="", metavar="NOTE", help="After reconciling files, explain what was reviewed.")
    run.add_argument("--also", action="append", default=[], help="Additional generated file to compare. Repeat as needed.")
    run.add_argument("--timeout", type=int, default=180, help="Seconds to wait for the Python entry (default 180).")
    args = parser.parse_args()
    try:
        return execute(Path.cwd().resolve(), args)
    except (OSError, ValueError, subprocess.SubprocessError, RecursionError) as exc:
        print(f"[HANDOFF ERROR] {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
