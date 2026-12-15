"""Build a portable local reader. User text is rendered as inert text, never as HTML."""
from __future__ import annotations

import argparse
import json
import tempfile
from pathlib import Path

from assess import fixture, input_changes, load_records, summary
from cases import CASES, make, requested
from publish import LABELS, title
from trials import HERE, assets, note, pick_value, plan, put, session


def dataset():
    records = load_records(HERE / "records")
    stats = summary()
    projects = []
    with tempfile.TemporaryDirectory() as tmp:
        for case in CASES:
            path = Path(tmp) / case
            make(path, case, 0)
            variants = {}
            for row in stats["projects"]:
                if row["case"] != case:
                    continue
                a, b = row["ids"]
                original, handoff = records[a], records[b]
                source = HERE / "records" / f"{a}.py.txt"
                value = pick_value(original["result"])
                materials, quotes = assets(case, value)
                variants[row["arm"]] = {
                    "row": row, "first": original["brief"], "brief": handoff["brief"],
                    "delta": handoff["result"], "previous": original["result"],
                    "source": source.read_text(encoding="utf-8") if source.is_file() else "",
                    "evidence": original["proof"],
                    "quotes": quotes, "materials": materials, "note": note(case, value),
                    "files_before": original["inputs"], "files_after": handoff["inputs"],
                }
            projects.append({"id": case, "name": title(case), "asked": requested(case),
                             "before": fixture(case, 0)[0], "after": fixture(case, 1)[0],
                             "edits": input_changes(case), "prompt": (path / "题面.md").read_text(encoding="utf-8"),
                             "runs": variants})
    prompts = {stage: {cond: session({"stage": stage, "arm": cond}) for cond in ("plain", "dev8")}
               for stage in ("initial", "handoff")}
    return {"labels": LABELS, "cases": projects, "stats": stats["groups"], "prompts": prompts,
            "sessions": len(plan())}


def build():
    template = (HERE / "reader_template.html").read_text(encoding="utf-8")
    if template.count("%%PAYLOAD%%") != 1:
        raise ValueError("Expected a single dataset")
    data = json.dumps(dataset(), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    return template.replace("%%PAYLOAD%%", data.replace("<", "\\u003c").replace(">", "\\u003e").replace("&", "\\u0026"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    put(args.destination, build())
    print("Wrote", args.destination.name)
