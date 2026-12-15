"""Separate, supplementary one-problem trial of a full paper deliverable."""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
from pathlib import Path

from check import ROOT, grade_csv, references

sys.path.insert(0, str(ROOT.parent))
from capture import documents, elapsed
from prepare import PLAIN, REVISIONS, SESSION, SKILL, STAMP, extract, fingerprints
from score import canonical

ASSIGNMENTS = {"37": "plain", "38": "dev5", "39": "dev4"}


def setup(root):
    if root.resolve().is_relative_to(ROOT.parents[2]):
        raise ValueError("Select an isolated project location outside the repository.")
    with tempfile.TemporaryDirectory() as tmp:
        for num, arm in ASSIGNMENTS.items():
            project = root / num
            project.mkdir(parents=True, exist_ok=False)
            shutil.copytree(ROOT / "problem", project / "problem_files")
            if arm in REVISIONS:
                script = extract(arm, Path(tmp) / arm, None)
                subprocess.run([sys.executable, "-S", str(script), "--project-root", str(project),
                                "--platform", "codex"], check=True, stdout=subprocess.DEVNULL)
            (project / "SESSION.md").write_bytes(
                SESSION.format(condition=PLAIN if arm == "plain" else SKILL).encode())
            (project / "stamp.py").write_bytes(STAMP.encode())


def amounts(text):
    text = unicodedata.normalize("NFKC", text).replace(",", "")
    text = re.sub(r"(?<=\d)\s*\.\s*(?=\d)", ".", text)
    return [bool(re.search(rf"(?<!\d){value//100}\.{value%100:02}(?!\d)", text))
            for value in references()]


def grade(record):
    docs = record["documents"]
    return {
        "schedule": grade_csv(record["schedule"]),
        "word_amounts": amounts(docs.get("word_text", "")),
        "pdf_amounts": amounts("\n".join(docs.get("pdf_text", []))),
        "pdf_pages": len(docs.get("pdf_text", [])),
        "tables": docs.get("tables", 0),
        "graphics": docs.get("graphics", 0),
        "equations": docs.get("equations", 0),
    }


def capture(root, dest):
    dest.mkdir(parents=True, exist_ok=False)
    for num, arm in ASSIGNMENTS.items():
        project = root / num
        output = project / "paper_output"
        inputs = fingerprints(project / "problem_files")
        if inputs != fingerprints(ROOT / "problem"):
            raise ValueError("The task changed")
        file = output / "schedule.csv"
        record = {"arm": arm, "id": num, "inputs": inputs, "elapsed_s": elapsed(project),
                  "documents": documents(output),
                  "schedule": file.read_bytes().decode("utf-8-sig", "replace") if file.is_file() else "",
                  "python_files": sorted(p.relative_to(output).as_posix() for p in output.rglob("*.py"))}
        (dest / f"{num}.json").write_bytes(canonical(record).encode())


def verify(folder):
    for num, arm in ASSIGNMENTS.items():
        record = json.loads((folder / f"{num}.json").read_text(encoding="utf-8"))
        if (record["arm"] != arm or record["id"] != num or
                record["inputs"] != fingerprints(ROOT / "problem")):
            raise ValueError(f"Input or label mismatch {num}")
        print(num, arm, record["elapsed_s"], grade(record))


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--prepare", type=Path, help="Create three new projects, then stop")
    mode.add_argument("--capture", type=Path, help="Capture three finished projects, without executing their code")
    cli.add_argument("--results", type=Path, default=ROOT / "results")
    args = cli.parse_args()
    if args.prepare:
        setup(args.prepare)
    else:
        if args.capture:
            capture(args.capture, args.results)
        verify(args.results)
