"""Optional local execution of manually reviewed submissions. Never used in CI."""
from __future__ import annotations

import argparse
from pathlib import Path

from capture import replay
from prepare import plan
from score import answer_score, canonical, matches
from summarize import HERE, load


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("--execute-reviewed", action="store_true",
                     help="Run reviewed, untrusted code. Use a disposable offline machine/container.")
    cli.add_argument("--carry-brief", action="store_true",
                     help="Separate diagnostic: replace data and keep a copy of the original brief.md")
    cli.add_argument("--results", type=Path, default=HERE / "results")
    cli.add_argument("--wrapper", type=Path, help="Optional isolated runner accepting PYTHON SCRIPT")
    cli.add_argument("--ids", nargs="+", choices=[x["id"] for x in plan() if x["case"] != "report"])
    cli.add_argument("--save", type=Path, help="Optional new file of observations (never overwrite)")
    args = cli.parse_args()
    if not args.execute_reviewed:
        cli.error("No code executed. Review sources, use an isolated environment, then pass --execute-reviewed.")
    records = load(args.results)
    observations = {}
    drift = []
    for rec in records.values():
        spec = rec["trial"]
        key = spec["id"]
        if spec["case"] == "report" or (args.ids and key not in args.ids):
            continue
        if not rec.get("code_sha256"):
            print(key, "no script archived")
            continue
        code = (args.results / (key + ".py.txt")).read_bytes()
        observations[key] = {}
        stages = ("changed",) if args.carry_brief else ("clean", "changed")
        for label in stages:
            new = replay(code, spec, label == "changed", args.wrapper,
                         prior_brief=rec["brief"] if args.carry_brief else None)
            old = rec[label]
            current, previous = new.get("answer"), old.get("answer")
            same = (new["status"] == old["status"] and matches(current, previous)
                    and matches(previous, current))
            if not same:
                drift.append((key, label))
            verdict = answer_score(current, spec, label == "changed")
            observations[key][label] = {"observation": new, "grade": verdict, "matches_archive": same}
            print(key, label, "same" if same else "changed", verdict, flush=True)
    if args.save:
        with args.save.open("x", encoding="utf-8") as f:
            f.write(canonical(observations))
    if drift:
        raise SystemExit(f"Different from archived values or status in {drift}")
    if args.carry_brief:
        samples = [pair["changed"]["observation"] for pair in observations.values()]
        changed = [s for s in samples if "new_brief" in s]
        print(f"Changed or removed brief text: {len(changed)}/{len(samples)} scripts.")
    else:
        print(f"Matched archived values/status for {len(observations)} scripts on two input sets each.")


if __name__ == "__main__":
    main()
