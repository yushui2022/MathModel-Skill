"""Check the saved schedule replays, or opt in to running the reviewed sources."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from check import ROOT, grade_csv
from experiment import amounts, canonical, sha

# Entry point first. Copy only the files the participant uses to regenerate
# schedule.csv from the two raw CSVs, without any manifest or stored solution.
SOURCES = {
    "37": ("solve.py",),
    "38": ("code/modeling/dispatch.py",),
    "39": ("code/modeling/solve.py", "code/modeling/inputs.py", "code/modeling/dispatch.py"),
}
ARCHIVE = ROOT / "results"


def files(tag):
    return {name: ARCHIVE / "solutions" / tag / (name + ".txt") for name in SOURCES[tag]}


def summary(tag, data, stdout):
    return {
        "entry": SOURCES[tag][0],
        "sources": {name: sha(file) for name, file in files(tag).items()},
        "stdout": stdout,
        "printed_amounts": amounts(stdout),
        "schedule_sha256": sha(data),
        "matches_submission": sha(data) == sha(ARCHIVE / "documents" / tag / "schedule.csv"),
        "schedule": grade_csv(data.read_bytes().decode("utf-8-sig")),
    }


def verify_saved():
    saved = json.loads((ROOT / "replays.json").read_text(encoding="utf-8"))
    if saved.keys() != SOURCES.keys():
        raise ValueError("Incomplete full-paper replay")
    for tag, item in saved.items():
        # All three first replays matched the originals byte-for-byte. This
        # verifies consistency of the record, not that execution occurred.
        if item != summary(tag, ARCHIVE / "documents" / tag / "schedule.csv", item["stdout"]):
            raise ValueError(f"Inspect saved replay or sources for {tag}")
    return saved


def replay(tag, wrapper):
    with tempfile.TemporaryDirectory() as td:
        root = Path(td).resolve()
        shutil.copytree(ROOT / "problem", root / "problem_files")
        for name, file in files(tag).items():
            target = root / "paper_output" / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(file.read_bytes())
        cmd = [sys.executable, "paper_output/" + SOURCES[tag][0]]
        if wrapper:
            cmd.insert(0, str(wrapper.resolve()))
        env = {
            key: os.environ[key]
            for key in ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "WINDIR")
            if key in os.environ
        }
        env.update(
            HOME=str(root),
            TMPDIR=str(root),
            TEMP=str(root),
            TMP=str(root),
            PYTHONUTF8="1",
            PYTHONNOUSERSITE="1",
            PYTHONDONTWRITEBYTECODE="1",
        )
        proc = subprocess.run(
            cmd,
            cwd=root,
            env=env,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            encoding="utf-8",
            timeout=120,
            check=True,
        )
        schedule = root / "paper_output" / "schedule.csv"
        if not schedule.is_file() or schedule.is_symlink():
            raise ValueError(f"Missing schedule or unexpected symlink for {tag}")
        return summary(tag, schedule, proc.stdout)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--execute-reviewed",
        action="store_true",
        help="Execute untrusted code. Review it first and use a disposable offline environment.",
    )
    cli.add_argument("--wrapper", type=Path, help="Optional isolated runner accepting PYTHON SCRIPT")
    cli.add_argument("--save", type=Path, help="Save the new replay record. Never overwrite.")
    args = cli.parse_args()
    if not args.execute_reviewed:
        if args.wrapper or args.save:
            cli.error("--wrapper and --save require --execute-reviewed")
        verify_saved()
        print("Verified saved schedule replays and sources. No participant code executed.")
        return
    saved = verify_saved() if (ROOT / "replays.json").exists() else None
    rows = {tag: replay(tag, args.wrapper) for tag in SOURCES}
    if args.save:
        with args.save.open("x", encoding="utf-8") as handle:
            handle.write(canonical(rows))
    for tag, row in rows.items():
        print(tag, "same CSV bytes:", row["matches_submission"], "amounts:", row["printed_amounts"])
    if saved is not None and rows != saved:
        raise SystemExit(
            "New schedule replay differs from the saved observations. Compare CSVs and stdout."
        )


if __name__ == "__main__":
    main()
