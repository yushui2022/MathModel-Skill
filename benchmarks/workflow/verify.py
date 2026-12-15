"""Cross-check records and reconstruct human edits. No submitted solver is imported."""
from __future__ import annotations

import argparse
import csv
import io
import json
import re
import tempfile
from datetime import datetime
from pathlib import Path
from zipfile import ZipFile

from assess import load_records, protected, summary
from retro import grade as retro_grade
from trials import HERE, PACKAGES, hashes, installer, plan, put, sha


def collect_proofs(records, projects):
    """Keep a small witness per match. Replace local absolute paths in machine reports."""
    saved = {}
    with tempfile.TemporaryDirectory() as tmp:
        sources = {arm: installer(Path(tmp), arm).parent / "skills" for arm in PACKAGES}
        for key, row in records.items():
            site = projects / key
            target = site / ".agents/skills"
            actual = {p: v for p, v in hashes(target).items() if "__pycache__" not in p.split("/")}
            arm = row["trial"]["arm"]
            expected = hashes(sources[arm]) if arm in sources else {}
            if actual != expected:
                raise ValueError(f"Unexpected skill content in {key}")
            if row["trial"]["prior"]:
                continue
            seen = {}
            for name, matches in row["proof"].items():
                if not matches:
                    continue
                raw_digest = row["inputs"][name]
                documents = []
                for path in matches:
                    file = site / "paper_output" / path
                    data = file.read_bytes()
                    if row["files"][path] != sha(data):
                        raise ValueError(f"Source file changed {key} {path}")
                    if sha(data) == raw_digest:
                        documents.append((0, 0, path, None))
                        continue
                    text = data.decode("utf-8", "strict")
                    if raw_digest not in text.lower():
                        raise ValueError(f"Missing checksum {key} {path}")
                    cleaned = text.replace(str(site.resolve()), "<PROJECT>")
                    if re.search(r"(/Users/|/private/var/|[A-Z]:\\Users\\)", cleaned):
                        continue
                    documents.append((int(cleaned != text) + 1, len(cleaned), path, cleaned))
                if not documents:
                    raise ValueError(f"Review evidence redaction for {key} {name}")
                _, _, path, text = min(documents)
                seen[path] = text
            saved[key] = seen
    return saved


def valid(path, items, record, token, key):
    text = items[path]
    if text is None:
        return record["files"][path] == token
    if "<PROJECT>" not in text and sha(text.encode()) != record["files"][path]:
        raise ValueError("Evidence text does not match its digest " + key)
    return token in text.lower()


def verify_proofs(records, proof):
    if set(proof) != {k for k, r in records.items() if not r["trial"]["prior"]}:
        raise ValueError("Incomplete witness index")
    for key, items in proof.items():
        record = records[key]
        for name, matches in record["proof"].items():
            token = record["inputs"][name]
            if matches and not any(valid(p, items, record, token, key) for p in items if p in matches):
                raise ValueError(f"Version observation not supported by witness {key} {name}")


def tree_digest(files):
    return sha(json.dumps(files, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode())


def verify_prepared(records, history):
    """Reconstruct each delivery tree as seen at the phase boundary, before anyone took over."""
    observed = json.loads((HERE / "prepared.json").read_bytes())
    if set(observed) != set(records):
        raise ValueError("Incomplete observation of the handoff boundary")
    arms = {"plain": (0, tree_digest({}))}
    if history:
        with tempfile.TemporaryDirectory() as tmp:
            for arm in PACKAGES:
                files = hashes(installer(Path(tmp), arm).parent / "skills")
                arms[arm] = len(files), tree_digest(files)
    for key, record in records.items():
        item = observed[key]
        spec = record["trial"]
        prior = spec["prior"]
        delivered = record["files"]
        if prior:
            old = records[prior]
            delivered = old["files"] | protected(spec["case"], old)
        if item["delivery_digest"] != tree_digest(delivered):
            raise ValueError("Delivery changed at the handoff boundary " + key)
        fingerprint = item["skill_files"], item["skills_digest"]
        if spec["arm"] != "plain" and not fingerprint[0]:
            raise ValueError("Missing skills " + key)
        if arms.setdefault(spec["arm"], fingerprint) != fingerprint:
            raise ValueError("Inconsistent installation " + key)


def verify_forecast_example(records):
    """Post-hoc check. No score is awarded for retaining rows or backing up confidential data."""
    files = json.loads((HERE / "forecast-excerpt.json").read_bytes())
    for session_id, paths in files.items():
        for name, contents in paths.items():
            if sha(contents.encode()) != records[session_id]["files"][name]:
                raise ValueError("Forecast excerpt changed " + session_id)
    original = records["01"]["inputs"]
    for name in ("预测.csv", "实际.csv"):
        item, = [v for k, v in files["01"].items() if Path(k).name.startswith(name[:-4] + "-")]
        if sha(item.replace("\r\n", "\n").encode()) != original[name]:
            raise ValueError("Could not verify the historical cleaned file " + name)
    rows = csv.DictReader(io.StringIO(files["03"]["daily.csv"].lstrip("\ufeff")))
    daily = sorted(rows, key=lambda row: int(row["实际表行号"]))
    table = "目标日,单量\n" + "".join(f"{row['目标日']},{row['实际单量']}\n" for row in daily)
    if sha(table.encode("utf-8-sig")) != records["03"]["inputs"]["实际.csv"]:
        raise ValueError("Could not verify the historical daily report")


def verify_outside(records):
    """Check supplementary notes on files outside the delivery. Never credit these in the score."""
    for key, note in json.loads((HERE / "outside.json").read_bytes()).items():
        first = records[key]
        expected = {k: v for k, v in first["inputs"].items() if k != "题面.md"}
        if (first["trial"]["prior"] or all(first["proof"].values()) or note["observed"] != expected
                or not note["path"].startswith("work/") or not re.fullmatch("[a-f0-9]{64}", note["file_sha256"])):
            raise ValueError("Inconsistent supplemental observation " + key)


def verify_times(records):
    starts, ends = [], []
    for key, spec in plan().items():
        record = records[key]
        if record["seconds"] is None:
            continue
        a, b = (datetime.fromisoformat(record["events"][k]) for k in ("start", "finish"))
        if record["seconds"] < 0 or abs((b - a).total_seconds() - record["seconds"]) > 1:
            raise ValueError("Clock mismatch " + key)
        if spec["prior"]:
            starts.append(a)
            if len(protected(spec["case"], records[spec["prior"]])) != 9:
                raise ValueError("Expected nine protected files")
        else:
            ends.append(b)
    if starts and ends and min(starts) < max(ends):
        raise ValueError("Handoff phase started before all original submissions finished")


def isolation():
    # Check source and both ZIPs, even when CI has a shallow checkout and no historical Git objects.
    repo = HERE.parents[1]
    sentinels = (b"benchmarks/workflow", b"benchmarks/skill_ab", b"p0_01",
                 "上轮入库总金额".encode(), "改名记为删除和新增".encode(), "上批合计用水".encode())

    def inspect(path, data):
        name = "/" + path.lower().replace("\\", "/")
        if "/benchmarks/" in name or "/evals/" in name or any(s in data.lower() for s in sentinels):
            raise ValueError("Evaluation material in installation content " + path)

    for path in (repo / "skills").rglob("*"):
        if path.is_file() and "__pycache__" not in path.parts:
            inspect(path.relative_to(repo).as_posix(), path.read_bytes())
    for suffix in ("", "-store"):
        with ZipFile(repo / "dist" / f"MathModel-Skill-Standard{suffix}.zip") as package:
            for path in package.namelist():
                inspect(path, package.read(path))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--collect", type=Path, help="Original run directory. Maintainers only, before publishing.")
    parser.add_argument("--save", type=Path)
    parser.add_argument("--history", action="store_true", help="Also check installation fingerprints against both Git ZIPs.")
    args = parser.parse_args()
    records = load_records(HERE / "records")
    verify_times(records)
    verify_prepared(records, args.history)
    isolation()
    if args.collect:
        if not args.save or args.save.exists():
            parser.error("Choose a new file for the version witnesses")
        proof = collect_proofs(records, args.collect.resolve())
        verify_proofs(records, proof)
        put(args.save, json.dumps(proof, sort_keys=True, ensure_ascii=False, indent=2) + "\n")
        return
    verify_outside(records)
    verify_forecast_example(records)
    verify_proofs(records, json.loads((HERE / "witnesses.json").read_text(encoding="utf-8")))
    replay = json.loads((HERE / "retro.json").read_text(encoding="utf-8"))
    if replay["zip_sha256"] != PACKAGES["dev8"][1]:
        raise ValueError("Retrospective tested a different build")
    print("Earlier-script diagnostic", retro_grade(replay["observations"]))
    report = summary()
    if json.loads((HERE / "summary.json").read_text(encoding="utf-8")) != report:
        raise ValueError("Saved scores differ from the original submissions")
    print("Verified", len(records), "sessions and", len(report["projects"]), "paired deliveries.")


if __name__ == "__main__":
    main()
