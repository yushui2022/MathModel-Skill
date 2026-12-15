"""Supplemental installer check, separate from agent scores. Runs only pinned installers and preflight."""
from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from assess import fixture
from trials import CASES, HERE, PACKAGES, hashes, installer, make, put, sha

UNRECORDED = "forecast1-without-manifest"
MEMO = "人工备注　校对结束前保留初稿和旧数据。\n".encode()


def read(path):
    return json.loads(path.read_bytes()) if path.is_file() else {}


def expected(case, batch):
    return {"problem_files/" + name: value for name, value in fixture(case, batch)[1].items()}


def code_check(raw, new):
    return {name: "added" if name not in raw else "removed" if name not in new else "modified"
            for name in sorted(raw.keys() | new.keys()) if raw.get(name) != new.get(name)}


def exercise(root, programs, key):
    def launch(*args):
        p = subprocess.run([sys.executable, "-B", *args], cwd=root, timeout=120, check=False,
                           stdin=subprocess.DEVNULL, capture_output=True)
        if p.returncode:
            raise RuntimeError(p.stdout.decode("utf-8", "replace")[-800:] + p.stderr.decode("utf-8", "replace")[-800:])

    case = key.split("-")[0]
    out = root / "paper_output"
    raw = root / "problem_files"
    make(raw, case, 0)
    target = ["--project-root", str(root), "--platform", "codex"]
    preflight = root / ".agents/skills/paper-workflow-orchestrator/scripts/preflight_check.py"
    launch("-S", programs["dev7"], *target)
    launch(preflight)
    manifest = out / "input_manifest.json"
    prior = {r["path"]: r["sha256"] for r in read(manifest)["entries"]}
    if prior != expected(case, 0):
        raise ValueError("Old manifest mismatch " + key)
    if key == UNRECORDED:
        manifest.rename(root.parent / "withheld.json")
    put(out / "brief.md", MEMO)
    raw.rename(root.parent / "previous")
    make(raw, case, 1)
    stable = hashes(out)
    launch("-S", programs["dev8"], *target, "--upgrade", "--check")
    launch("-S", programs["dev8"], *target, "--upgrade")
    untouched = stable == hashes(out)
    phases = []
    for _ in range(2):
        launch(preflight, "--scope", "review")
        baseline = read(out / "handoff/baseline.json")
        report = read(out / "handoff/review.json")
        active = {r["path"]: r["sha256"] for r in read(manifest)["entries"]}
        phases.append({"old": baseline.get("raw"), "current": active, "delta": report.get("inputs"),
                       "status": report.get("status"), "memo": sha((out / "brief.md").read_bytes())})
    return {"install_preserved": untouched, "preflights": phases,
            "raw_unchanged": hashes(raw) == fixture(case, 1)[1]}


def grade(data):
    if data["zip_sha256"] != {k: v[1] for k, v in PACKAGES.items()}:
        raise ValueError("Wrong upgrade packages")
    if set(data["cases"]) != {*CASES, UNRECORDED}:
        raise ValueError("Missing migration case")
    for name, obs in data["cases"].items():
        case = name.split("-")[0]
        old, new = expected(case, 0), expected(case, 1)
        diff = code_check(old, new)
        available = bool(diff) and name != UNRECORDED
        target = {"old": old if available else None, "current": new, "delta": diff if available else None,
                  "status": "REVIEW_REQUIRED" if available else None, "memo": sha(MEMO)}
        if not obs["install_preserved"] or not obs["raw_unchanged"] or obs["preflights"] != [target, target]:
            raise ValueError("Migration observation differs in " + name)
    print("Verified 12 upgrades with manifests and one missing-manifest control. No model scores added.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--exercise", action="store_true", help="Recreate 13 isolated projects with the pinned ZIPs.")
    parser.add_argument("--save", type=Path)
    for name in PACKAGES:
        parser.add_argument("--" + name, type=Path)
    args = parser.parse_args()
    if not args.exercise:
        if args.save or args.dev7 or args.dev8:
            parser.error("Use --exercise to run installers.")
        grade(read(HERE / "migration.json"))
        return
    if not args.save or args.save.exists():
        parser.error("Choose a new file with --save.")
    cases = {}
    with tempfile.TemporaryDirectory() as temp:
        programs = {arm: installer(Path(temp), arm, getattr(args, arm)) for arm in PACKAGES}
        for name in (*CASES, UNRECORDED):
            with tempfile.TemporaryDirectory() as d:
                cases[name] = exercise(Path(d).resolve() / "project", programs, name)
                print("Captured", name, flush=True)
    payload = {"zip_sha256": {k: v[1] for k, v in PACKAGES.items()}, "cases": cases}
    put(args.save, json.dumps(payload, ensure_ascii=False, indent=2, sort_keys=True) + "\n")
    grade(payload)


if __name__ == "__main__":
    main()
