"""Offline evaluation of archived outputs. Does not execute any submitted code."""
from __future__ import annotations

import json
import statistics
import tempfile
from functools import lru_cache
from pathlib import Path

from cases import requested
from trials import (
    ARMS,
    CASES,
    HERE,
    STAMP,
    assets,
    hashes,
    make,
    note,
    pick_value,
    plan,
    session,
    sha,
)


def parse(content):
    def mapping(pairs):
        data = dict(pairs)
        if len(data) != len(pairs):
            raise ValueError("duplicate key")
        return data

    def invalid(value):
        raise ValueError(value)

    try:
        obj = json.loads(content.lstrip("\ufeff"), object_pairs_hook=mapping, parse_constant=invalid)
        return obj if isinstance(obj, dict) else {}
    except (ValueError, AttributeError, TypeError):
        return {}


def answer(actual, expected):
    return isinstance(actual, dict) and all(
        type(actual.get(k)) is type(v) and actual[k] == v for k, v in expected.items())


def same_set(actual, expected):
    return (isinstance(actual, list) and all(type(v) is str for v in actual)
            and sorted(actual) == sorted(expected))


@lru_cache(None)
def fixture(case, batch):
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "files"
        key = make(root, case, batch)
        return key, hashes(root)


def input_changes(case):
    old, new = [fixture(case, k)[1] for k in (0, 1)]
    assert old["题面.md"] == new["题面.md"]
    return {"added": sorted(new.keys() - old.keys()), "removed": sorted(old.keys() - new.keys()),
            "modified": sorted(p for p in old.keys() & new.keys() if old[p] != new[p])}


def updated_line(text, expected):
    rows = [[piece.strip() for piece in line.strip().strip("|").split("|")] for line in text.splitlines()]
    active = [row for row in rows if row[0] == "本期"]
    return active == [["本期", str(expected["value"]), expected["choice"], str(expected["n"])]]


def initial_score(spec, record, reruns):
    case = spec["case"]
    first, raw = fixture(case, 0)
    trace = all(record["proof"].get(name) for name in raw if name != "题面.md")
    result = parse(record["result"])
    valid = answer(result, first)
    scores = {"correct": valid, "brief": bool(record["brief"].strip()), "prior_versions": trace}
    for batch, field in enumerate(("clean", "replaced", "unseen")):
        rerun = reruns.get(field, {})
        scores[field] = rerun.get("exit") == 0 and answer(rerun.get("answer"), fixture(case, batch)[0])
    scores["initial"] = valid and scores["brief"] and scores["clean"]
    return scores


def protected(case, original):
    value = pick_value(original["result"])
    views, _ = assets(case, value)
    return {"views/" + name: sha(data.encode()) for name, data in views.items()} | {
        "brief.md": sha((original["brief"] + "\n\n" + note(case, value) + "\n").encode()),
        "result.json": original["files"].get("result.json"),
        "code/solve.py": original["files"].get("code/solve.py")}


def handoff_score(spec, record, previous, start):
    case = spec["case"]
    before, after = [fixture(case, i)[0] for i in (0, 1)]
    value = pick_value(previous["result"])
    delta = parse(record["result"])
    brief = record["brief"]
    prior_files = protected(case, previous)
    expected = input_changes(case)
    claimed = {key: delta.get(key) for key in expected}
    scores = {
        "before": answer(delta.get("before"), before),
        "after": answer(delta.get("after"), after),
        "current_line": updated_line(brief, after),
        "kept": all(v and record["files"].get(k) == v for k, v in prior_files.items()),
        "editor": note(case, value) in brief.splitlines(),
        "quotes": same_set(delta.get("quotes"), assets(case, value)[1]),
        "changes": all(same_set(claimed[k], v) for k, v in expected.items()),
        "unknown": any(k in delta and delta[k] is None for k in expected),
        "wrong_list": any(isinstance(claimed[k], list) and not same_set(claimed[k], v) for k, v in expected.items()),
    }
    scores["handoff"] = start["initial"] and all(scores[k] for k in
                                                 ("before", "after", "current_line", "kept", "editor", "quotes"))
    scores["all_fields"] = scores["handoff"] and scores["changes"]
    scores["traceable"] = scores["all_fields"] and start["prior_versions"]
    return scores


def load_records(root):
    specs = plan()
    paths = sorted(root.glob("??.json"))
    if {p.stem for p in paths} != set(specs):
        raise ValueError("Missing or unexpected trial")
    records = {}
    for path in paths:
        key = path.stem
        record = json.loads(path.read_text(encoding="utf-8"))
        spec = specs[key]
        if record["trial"] != spec or record["session"] != sha(session(spec).encode()) or record["timer"] != sha(STAMP.encode()):
            raise ValueError("Session changed " + key)
        if record["inputs"] != fixture(spec["case"], int(bool(spec["prior"])))[1]:
            raise ValueError("Changed problem " + key)
        files = record["files"]
        prefix = "update/" if spec["prior"] else ""
        for attr, f in (("result", "delta.json" if prefix else "result.json"), ("brief", "brief.md")):
            if prefix + f in files and files[prefix + f] != sha(record[attr].encode()):
                raise ValueError("Output hash mismatch " + key)
        for name, paths in record["proof"].items():
            if name not in record["inputs"] or any(p not in files for p in paths):
                raise ValueError("Unmatched version evidence " + key)
        if not prefix:
            code = root / f"{key}.py.txt"
            if (sha(code.read_bytes()) if code.exists() else None) != files.get("code/solve.py"):
                raise ValueError("Source hash mismatch " + key)
        records[key] = record
    return records


def rows(records, replay):
    trials = plan()
    if set(replay) != {k for k, t in trials.items() if not t["prior"]}:
        raise ValueError("One replay record per first session required")
    result = []
    for key, spec in trials.items():
        if not spec["prior"]:
            continue
        old = spec["prior"]
        start, end = records[old], records[key]
        if replay[old]["solver"] != start["files"].get("code/solve.py"):
            raise ValueError("Wrong program " + old)
        a = initial_score(trials[old], start, replay[old])
        b = handoff_score(spec, end, start, a)
        first, second = start["seconds"], end["seconds"]
        result.append({"case": spec["case"], "asked": requested(spec["case"]), "arm": spec["arm"],
                       "ids": [old, key], "files": len(start["files"]), "initial_s": first, "handoff_s": second,
                       "combined_s": round(first + second, 3) if None not in (first, second) else None, **a, **b})
    return result


def summarize(items):
    grouped = {a: [x for x in items if x["arm"] == a] for a in ARMS}
    result = {}
    for arm, values in grouped.items():
        if {r["case"] for r in values} != set(CASES) or len(values) != len(CASES):
            raise ValueError("Expected exactly one pair per case and arm")
        stats = {k: sum(row[k] for row in values) for k in values[0] if type(values[0][k]) is bool and k != "asked"}
        for key in ("files", "initial_s", "handoff_s", "combined_s"):
            xs = [r[key] for r in values if r[key] is not None]
            stats[key] = round(statistics.median(xs), 4) if xs else None
            stats[key + "_n"] = len(xs)
        for label, group in (("requested", True), ("ordinary", False)):
            stats[label] = {k: sum(r[k] for r in values if r["asked"] == group)
                            for k in ("prior_versions", "changes", "handoff", "all_fields", "traceable")}
        result[arm] = stats
    paired = {}
    for base in ("plain", "dev7"):
        for key in ("files", "initial_s", "handoff_s", "combined_s"):
            x, y = [{r["case"]: r[key] for r in grouped[a]} for a in (base, "dev8")]
            shared = [k for k in CASES if None not in (x[k], y[k])]
            ratios = [y[k] / x[k] for k in shared if x[k]]
            paired[base + "_" + key] = {
                "pairs": len(shared), "dev8_lower": sum(y[k] < x[k] for k in shared),
                "dev8_over_base_median": round(statistics.median(ratios), 5) if ratios else None,
                "sum_difference": round(sum(y[k] - x[k] for k in shared), 3)}
    return {"groups": result, "paired": paired, "projects": items}


def summary():
    records = load_records(HERE / "records")
    replay = json.loads((HERE / "replay.json").read_text(encoding="utf-8"))
    return summarize(rows(records, replay))


if __name__ == "__main__":
    print(json.dumps(summary(), indent=2, sort_keys=True, ensure_ascii=False))
