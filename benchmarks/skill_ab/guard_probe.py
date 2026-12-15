"""Post-hoc software check. Only run the two reviewed, pinned release payloads."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from prepare import REVISIONS, extract, fingerprints
from score import canonical
from tasks import CASES, ROUNDS, generate

HERE = Path(__file__).resolve().parent


def run(project, *args):
    return subprocess.run([sys.executable, *map(str, args)], cwd=project, capture_output=True,
                          encoding="utf-8", errors="replace", timeout=90)


def trial(project, installer, case, r):
    folder = project / "problem_files"
    generate(folder, case, r)
    old = fingerprints(folder)
    run(project, "-S", installer, "--project-root", project, "--platform", "codex").check_returncode()
    scripts = project / ".agents/skills/paper-workflow-orchestrator/scripts"
    run(project, scripts / "preflight_check.py").check_returncode()
    report = project / "paper_output/qa/workflow_guard_report.json"

    def guard():
        report.unlink(missing_ok=True)
        x = run(project, scripts / "workflow_guard.py", "--step", "S0")
        q = json.loads(report.read_text(encoding="utf-8"))
        if (x.returncode, q["status"]) not in {(0, "PASS"), (1, "FAIL")}:
            raise RuntimeError("Inconsistent exit or status")
        return {"status": q["status"], "failures": q["failures"]}

    original = guard()
    # Pick one tabular source deterministically. Change a numeric byte without
    # changing length, then delete it, then restore it and add a different file.
    name = min(k for k in old if k.endswith((".csv", ".txt")))
    target = folder / name
    data = target.read_bytes()
    i = max(i for i, b in enumerate(data) if 48 <= b <= 57)
    target.write_bytes(data[:i] + (b"1" if data[i] == 48 else b"0") + data[i+1:])
    modified = guard()
    target.unlink()
    missing = guard()
    target.write_bytes(data)
    if fingerprints(folder) != old:
        raise ValueError("Originals not restored")
    (folder / "补交记录.csv").write_bytes("编号,值\nX,77\n".encode("utf-8-sig"))
    added = guard()
    return {"case": case, "round": r, "target": name, "original": original,
            "modified": modified, "missing": missing, "added": added}


def probe(installer):
    rows = []
    for case in CASES:
        for r in ROUNDS:
            with tempfile.TemporaryDirectory() as tmp:
                rows.append(trial(Path(tmp).resolve(), installer, case, r))
    return rows


def stats(data):
    return {arm: {k: sum(x[k]["status"] == status for x in rows)
                  for k, status in (("original", "PASS"), ("modified", "FAIL"),
                                    ("missing", "FAIL"), ("added", "FAIL"))}
            for arm, rows in data.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arm in REVISIONS:
        parser.add_argument(f"--{arm}-zip", type=Path)
    parser.add_argument("--save", type=Path, help="Write new observations, otherwise compare with guard.json")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        result = {arm: probe(extract(arm, Path(tmp) / arm, getattr(args, f"{arm}_zip")))
                  for arm in REVISIONS}
    print(canonical(stats(result)))
    if args.save:
        with args.save.open("xb") as f:
            f.write(canonical(result).encode())
    elif json.loads((HERE / "guard.json").read_text(encoding="utf-8")) != result:
        raise SystemExit("Guard observations differ. Check the environment and pinned packages.")
