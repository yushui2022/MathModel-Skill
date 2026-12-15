"""Capture deliverables and optionally replay reviewed solvers. Never run this in CI."""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from datetime import UTC, datetime
from pathlib import Path

from assess import parse
from trials import HERE, hashes, make, plan, put, sha


def read(file):
    return file.read_bytes() if file.is_file() else b""


def timing(project):
    events = {}
    seconds = None
    start = None
    for name in ("start", "finish"):
        file = project / f".{name}.json"
        if file.is_file():
            data = json.loads(read(file))
            events[name] = datetime.fromtimestamp(data["unix"], UTC).isoformat(timespec="milliseconds")
            if name == "start":
                start = data["clock"]
            elif start is not None and data["clock"] >= start:
                seconds = round(data["clock"] - start, 3)
    return events, seconds


def capture(project, spec):
    out = project / "paper_output"
    for path in project.rglob("*"):
        if path.is_symlink() or not (path.is_dir() or path.is_file()):
            raise ValueError("Unexpected link or special file")
    raw = hashes(project / "problem_files")
    outputs = {k: v for k, v in hashes(out).items() if "__pycache__" not in Path(k).parts and Path(k).name != ".DS_Store"}
    evidence = {k: [] for k in raw if k != "题面.md"}
    for file, digest in outputs.items():
        blob = (out / file).read_bytes()
        for source, matches in evidence.items():
            token = raw[source]
            if token == digest or token.encode() in blob.lower():
                matches.append(file)
    revised = bool(spec["prior"])
    folder = out / "update" if revised else out
    answer = read(folder / ("delta.json" if revised else "result.json")).decode()
    report = read(folder / "brief.md").decode()
    events, duration = timing(project)
    return {"trial": spec, "seconds": duration, "events": events, "files": outputs, "inputs": raw,
            "proof": evidence, "result": answer, "brief": report, "session": sha(read(project / "SESSION.md")),
            "timer": sha(read(project / "stamp.py"))}


def replay(script, case, batch, wrapper):
    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp).resolve()
        make(project / "problem_files", case, batch)
        entry = "paper_output/code/solve.py"
        put(project / entry, script)
        command = [sys.executable, entry]
        if wrapper:
            command.insert(0, str(wrapper.resolve()))
        env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "WINDIR") if k in os.environ}
        env.update(HOME=str(project), TEMP=str(project), TMPDIR=str(project), TMP=str(project),
                   PYTHONUTF8="1", OPENBLAS_NUM_THREADS="1", PYTHONNOUSERSITE="1", PYTHONDONTWRITEBYTECODE="1",
                   MPLCONFIGDIR=str(project / ".mpl"))
        try:
            proc = subprocess.run(command, cwd=project, env=env, capture_output=True, timeout=120, check=False,
                                  stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            return {"exit": "timeout"}
        if proc.returncode:
            print(proc.stderr.decode("utf-8", "replace")[-500:], file=sys.stderr)
        output = project / "paper_output/result.json"
        if output.is_symlink() or not output.resolve().is_relative_to(project):
            return {"exit": "invalid"}
        return {"exit": proc.returncode, "answer": parse(read(output).decode("utf-8", "replace"))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--projects", type=Path, help="Capture outputs without executing submitted code.")
    parser.add_argument("--records", type=Path, default=HERE / "records")
    parser.add_argument("--execute-reviewed", action="store_true")
    parser.add_argument("--save", type=Path)
    parser.add_argument("--wrapper", type=Path, help="Offline execution wrapper accepting PYTHON SCRIPT.")
    parser.add_argument("--ids", nargs="+", choices=plan())
    args = parser.parse_args()
    if bool(args.projects) == args.execute_reviewed:
        parser.error("Provide --projects or explicitly execute previously reviewed solvers.")
    if args.execute_reviewed and (not args.save or args.save.exists()):
        parser.error("Provide a new output path with --save.")
    replays = {}
    for key, trial in plan().items():
        if args.ids and key not in args.ids:
            continue
        code = args.records / (key + ".py.txt")
        if args.projects:
            project = args.projects / key
            record = capture(project, trial)
            path = args.records / f"{key}.json"
            if path.exists() or code.exists():
                raise ValueError(f"Use an empty capture directory for {key}")
            if not trial["prior"] and (project / "paper_output/code/solve.py").is_file():
                put(code, read(project / "paper_output/code/solve.py"))
            put(path, json.dumps(record, sort_keys=True, indent=2, ensure_ascii=False) + "\n")
            print(key, record["seconds"], len(record["files"]), flush=True)
        elif not trial["prior"]:
            source = read(code)
            item = {"solver": sha(source) if code.exists() else None}
            if source:
                for batch, label in enumerate(("clean", "replaced", "unseen")):
                    item[label] = replay(source, trial["case"], batch, args.wrapper)
            replays[key] = item
            print(key, [t["exit"] for t in item.values() if isinstance(t, dict)], flush=True)
    if args.execute_reviewed:
        put(args.save, json.dumps(replays, sort_keys=True, indent=2, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
