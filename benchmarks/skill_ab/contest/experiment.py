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
from capture import diagnostics, documents, elapsed, timestamps
from prepare import PLAIN, REVISIONS, SESSION, SKILL, STAMP, extract, fingerprints, sha
from score import canonical
from evidence import verify_docs, verify_time

ASSIGNMENTS = {"37": "plain", "38": "dev5", "39": "dev4"}


def setup(root, archives=None):
    if root.resolve().is_relative_to(ROOT.parents[2]):
        raise ValueError("Select an isolated project location outside the repository.")
    with tempfile.TemporaryDirectory() as tmp:
        for num, arm in ASSIGNMENTS.items():
            project = root / num
            project.mkdir(parents=True, exist_ok=False)
            shutil.copytree(ROOT / "problem", project / "problem_files")
            if arm in REVISIONS:
                script = extract(arm, Path(tmp) / arm, (archives or {}).get(arm))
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
        if (project / ".agents").exists() != (arm != "plain"):
            raise ValueError("Installation condition mismatch")
        if inputs != fingerprints(ROOT / "problem"):
            raise ValueError("The task changed")
        file = output / "schedule.csv"
        record = {"arm": arm, "id": num, "inputs": inputs, "elapsed_s": elapsed(project),
                  "timestamps_utc": timestamps(project), "diagnostics": diagnostics(output),
                  "documents": documents(output),
                  "schedule_sha256": sha(file) if file.is_file() else None,
                  "schedule": file.read_bytes().decode("utf-8-sig", "replace") if file.is_file() else "",
                  "python_files": sorted(p.relative_to(output).as_posix() for p in output.rglob("*.py"))}
        (dest / f"{num}.json").write_bytes(canonical(record).encode())


def verify(folder, *, archive=False):
    if {f.stem for f in folder.glob("*.json")} != set(ASSIGNMENTS):
        raise ValueError("Expected one observation per condition")
    results = {}
    for num, arm in ASSIGNMENTS.items():
        record = json.loads((folder / f"{num}.json").read_text(encoding="utf-8"))
        if (record["arm"] != arm or record["id"] != num or
                record["inputs"] != fingerprints(ROOT / "problem")):
            raise ValueError(f"Input or label mismatch {num}")
        verify_time(record)
        result = grade(record)
        if archive:
            dest = folder / "documents" / num
            docs = verify_docs(dest, record)
            schedule = dest / "schedule.csv"
            raw = schedule.read_bytes() if schedule.exists() else b""
            if record.get("schedule_sha256") != (sha(schedule) if schedule.exists() else None):
                raise ValueError(f"Schedule hash differs in {num}")
            if raw.decode("utf-8-sig", "replace") != record["schedule"]:
                raise ValueError(f"Schedule text differs in {num}")
            if grade({**record, "documents": docs}) != result:
                raise ValueError(f"Check PDF extraction or the grading of {num}")
        results[arm] = {"id": num, "elapsed_s": record["elapsed_s"], **result}
        print(num, arm, record["elapsed_s"], result)
    return {"reference_cents": list(references()), "by_arm": results}


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--prepare", type=Path, help="Create three new projects, then stop")
    mode.add_argument("--capture", type=Path, help="Capture three finished projects, without executing their code")
    cli.add_argument("--results", type=Path, default=ROOT / "results")
    cli.add_argument("--write", action="store_true", help="Regenerate the published supplementary summary")
    for arm in REVISIONS:
        cli.add_argument(f"--{arm}-zip", type=Path)
    args = cli.parse_args()
    if args.prepare:
        setup(args.prepare, {arm: getattr(args, f"{arm}_zip") for arm in REVISIONS})
    else:
        if args.capture:
            capture(args.capture, args.results)
        archive = args.results.resolve() == (ROOT / "results").resolve() and not args.capture
        outcome = verify(args.results, archive=archive)
        if archive:
            output = ROOT / "summary.json"
            if args.write:
                output.write_bytes(canonical(outcome).encode())
            elif json.loads(output.read_text(encoding="utf-8")) != outcome:
                raise SystemExit("Supplementary summary differs from the saved grades.")
