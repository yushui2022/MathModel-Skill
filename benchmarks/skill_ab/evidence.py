"""Check archived deliverables, without running any code contained in them."""
from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

from capture import documents
from prepare import plan, sha
from score import answer_score, document_score

HERE = Path(__file__).resolve().parent


def verify_time(record):
    times = record["timestamps_utc"]
    if record["elapsed_s"] is not None:
        start, end = (datetime.fromisoformat(times[k]) for k in ("start", "finish"))
        if (record["elapsed_s"] < 0 or abs((end - start).total_seconds() - record["elapsed_s"]) > 1):
            raise ValueError("Check wall-clock adjustments or inconsistent markers")
        return start
    return None


def verify_docs(folder, record):
    saved = record["documents"]
    for ext in ("docx", "pdf"):
        digest = saved.get(f"{ext}_sha256")
        file = folder / f"final_paper.{ext}"
        if file.is_symlink() or (sha(file) if file.is_file() else None) != digest:
            raise ValueError(f"Archive differs from the recorded {ext} at {folder.name}")
    observed = documents(folder)
    # PDF text extraction may vary slightly across pypdf versions. Compare the
    # original bytes, page count and the exact scoring fields independently.
    for key in ("tables", "graphics", "equations", "word_text"):
        if observed.get(key) != saved.get(key):
            raise ValueError(f"Document field {key} differs at {folder.name}")
    if len(observed.get("pdf_text", [])) != len(saved.get("pdf_text", [])):
        raise ValueError(f"Page count differs at {folder.name}")
    if "trial" in record:
        spec = record["trial"]
        if document_score(saved, spec) != document_score(observed, spec):
            raise ValueError(f"Short report checks differ at {folder.name}")
    return observed


def verify_replays(folder):
    """Check the two published environment replays as data. No participant imports."""
    trials = {t["id"]: t for t in plan() if t["case"] != "report"}
    for version in ("3.11", "3.12"):
        archive = folder / "replays" / f"python-{version}.json"
        rows = json.loads(archive.read_text(encoding="utf-8"))
        if set(rows) != set(trials):
            raise ValueError(f"Incomplete {version} replay")
        for key, stages in rows.items():
            rec = json.loads((folder / f"{key}.json").read_text(encoding="utf-8"))
            if set(stages) != {"clean", "changed"}:
                raise ValueError(f"Incomplete pair {key}")
            for stage, sample in stages.items():
                recorded = rec[stage]
                grade = answer_score(recorded.get("answer"), trials[key], stage == "changed")
                if (sample["observation"] != recorded or sample["matches_archive"] is not True
                        or sample["grade"] != grade):
                    raise ValueError(f"Recheck published replay in {version}, trial {key}, {stage}")


def verify_briefs(folder):
    """Check the post-hoc text replay separately from the primary scores."""
    trials = {t["id"]: t for t in plan() if t["case"] != "report"}
    archive = folder / "replays" / "carry-brief.json"
    rows = json.loads(archive.read_text(encoding="utf-8"))
    if set(rows) != set(trials):
        raise ValueError("Incomplete carry-brief replay")
    changed = []
    for key, spec in trials.items():
        record = json.loads((folder / f"{key}.json").read_text(encoding="utf-8"))
        pair = rows[key]
        sample = pair["changed"]
        observed = sample["observation"].copy()
        before = record["brief"]
        after = observed.pop("new_brief", before)
        if (not after or observed.pop("brief_before_sha256") != hashlib.sha256(before.encode()).hexdigest()
                or observed.pop("brief_after_sha256") != hashlib.sha256(after.encode()).hexdigest()):
            raise ValueError(f"Inconsistent brief text in trial {key}")
        if (set(pair) != {"changed"} or observed != record["changed"] or sample["matches_archive"] is not True
                or sample["grade"] != answer_score(observed["answer"], spec, True)
                or observed["answer"] == record["original"]["answer"]):
            raise ValueError(f"Inconsistent numerical replay in trial {key}")
        if before != after:
            changed.append(key)
    return changed


def verify_main(folder):
    for trial in plan():
        tag = trial["id"]
        record = json.loads((folder / f"{tag}.json").read_text(encoding="utf-8"))
        verify_time(record)
        if trial["case"] == "report":
            verify_docs(folder / "documents" / tag, record)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--folder", type=Path, default=HERE / "results")
    target = cli.parse_args().folder
    verify_main(target)
    if target.resolve() == (HERE / "results").resolve():
        verify_replays(target)
        updates = verify_briefs(target)
        print("Saved replacement-data scripts with a different brief:", updates)
        print("All 120 saved observations of the additional script replays match, including output hashes.")
    print("Archive verified. Checked time markers, DOCX and PDF for the primary experiment.")
