"""Optional live replay of archived, reviewed entries. Never executed by CI."""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
FIRST = HERE.parent / "skill_ab"
sys.path.insert(0, str(FIRST))
from score import matches
from tasks import generate

# Insert only an optional process wrapper around the child, never modify the package or the solver.
WRAP = """
import subprocess, sys
sys.path.insert(0, sys.argv[1])
import handoff
wrapper = sys.argv[2]
original = subprocess.run
def isolated(cmd, **kwargs):
    return original([wrapper, *cmd], **kwargs)
subprocess.run = isolated
sys.argv = ['handoff.py', *sys.argv[3:]]
raise SystemExit(handoff.main())
"""


def sha(data):
    return hashlib.sha256(data).hexdigest()


def recreate(folder, root, key, wrapper):
    record = json.loads((FIRST / "results" / f"{key}.json").read_text(encoding="utf-8"))
    spec = record["trial"]
    code = (FIRST / "results" / f"{key}.py.txt").read_bytes()
    if sha(code) != record["code_sha256"]:
        raise ValueError(f"Changed solver {key}")
    source = root / "problem_files"
    generate(source, spec["case"], spec["round"])
    new = folder / ("after-" + key)
    generate(new, spec["case"], spec["round"], changed=True)
    out = root / "paper_output"
    (out / "code").mkdir(parents=True)
    (out / "code/solve.py").write_bytes(code)
    brief = out / "brief.md"
    brief.write_bytes(record["brief"].encode())
    scripts = folder / "package/skills/paper-workflow-orchestrator/scripts"
    run = ["run", "--entry", "paper_output/code/solve.py", "--result", "paper_output/answer.json"]
    env = {k: os.environ[k] for k in ("PATH", "LANG", "LC_ALL", "SYSTEMROOT", "WINDIR") if k in os.environ}
    env.update(HOME=str(root), TEMP=str(root), TMPDIR=str(root), TMP=str(root), MPLCONFIGDIR=str(root / ".mpl"),
               PYTHONUTF8="1", OPENBLAS_NUM_THREADS="1", PYTHONDONTWRITEBYTECODE="1", PYTHONNOUSERSITE="1")

    def invoke(*args):
        command = [sys.executable, str(scripts / "handoff.py")]
        if wrapper:
            command = [sys.executable, "-c", WRAP, str(scripts), str(wrapper)]
        proc = subprocess.run([*command, *args], env=env, cwd=root, timeout=210,
                              stdin=subprocess.DEVNULL, capture_output=True, check=False)
        if proc.returncode not in (0, 1):
            print(proc.stderr.decode("utf-8", errors="replace")[-600:], file=sys.stderr)
        return proc.returncode

    codes = [invoke(*run), invoke("check")]
    shutil.move(source, folder / ("before-" + key))
    shutil.move(new, source)
    codes.append(invoke("check"))
    codes.append(invoke(*run))
    review = out / "handoff/review.json"
    info = json.loads(review.read_text(encoding="utf-8")) if review.is_file() else {}
    candidate = info.get("candidate") or {}
    revised = root / candidate.get("directory", "missing") / "paper_output/answer.json"
    original = out / "answer.json"

    def answer(file):
        return json.loads(file.read_text(encoding="utf-8-sig")) if file.is_file() else None

    return {"codes": codes, "original": answer(original), "recomputed": answer(revised),
            "brief_sha256": sha(brief.read_bytes()) if brief.is_file() else None,
            "identified": info.get("impacted", {}).get("paper_output/brief.md", {}).get("role") == "doc",
            "lines": sorted({h["line"] for h in info.get("hits", []) if h["path"] == "paper_output/brief.md"}),
            "inputs": info.get("inputs"), "values": info.get("values", [])}


def flatten(value, path=""):
    if isinstance(value, list):
        value = {str(i): item for i, item in enumerate(value)}
    if isinstance(value, dict):
        for key, row in value.items():
            yield from flatten(row, path + "/" + key.replace("~", "~0").replace("/", "~1"))
    else:
        yield path, value


def grade(records):
    cases = {f.stem: json.loads(f.read_text(encoding="utf-8")) for f in (FIRST / "results").glob("??.json")}
    cases = {k: v for k, v in cases.items() if v["trial"]["case"] != "report"}
    if records.keys() != cases.keys() or len(records) != 30:
        raise ValueError("Expected all 30 original programs")
    results = {}
    for key, item in records.items():
        old = cases[key]
        first = old["clean"]["answer"]
        second = old["changed"]["answer"]
        a, b = dict(flatten(item["original"])), dict(flatten(item["recomputed"]))
        want = {k: (a.get(k), b.get(k)) for k in a.keys() | b.keys()
                if k not in a or k not in b or a[k] != b[k]}
        got = {row["key"]: ((row["before"] or {}).get("value"), (row["after"] or {}).get("value"))
               for row in item["values"]}
        results[key] = {
            "successful_replay": item["codes"] == [0, 0, 1, 1],
            "original": matches(item["original"], first) and matches(first, item["original"]),
            "changed": matches(item["recomputed"], second) and matches(second, item["recomputed"]),
            "field_diffs": bool(want) and got == want and len(got) == len(item["values"]),
            "brief_flag": item["identified"], "line_hint": bool(item["lines"]),
            "brief_kept": item["brief_sha256"] == sha(old["brief"].encode()),
        }
    return {k: sum(t[k] for t in results.values()) for k in next(iter(results.values()))}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path)
    parser.add_argument("--wrapper", type=Path)
    parser.add_argument("--save", type=Path)
    parser.add_argument("--execute-reviewed", action="store_true")
    args = parser.parse_args()
    if args.execute_reviewed:
        if not args.zip or not args.save or args.save.exists():
            parser.error("Supply the frozen ZIP and a new observation path.")
        records = {}
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp).resolve()
            with ZipFile(args.zip) as archive:
                archive.extractall(folder / "package")
            for script in sorted((FIRST / "results").glob("??.py.txt")):
                key = script.name[:2]
                if json.loads(script.with_name(key + ".json").read_text(encoding="utf-8"))["trial"]["case"] == "report":
                    continue
                records[key] = recreate(folder, folder / key, key, args.wrapper.resolve() if args.wrapper else None)
                print(key, records[key]["codes"], flush=True)
        payload = {"zip_sha256": sha(args.zip.read_bytes()), "observations": records}
        with args.save.open("x", encoding="utf-8") as f:
            json.dump(payload, f, ensure_ascii=False, sort_keys=True, indent=2)
            f.write("\n")
    else:
        payload = json.loads((HERE / "retro.json").read_text(encoding="utf-8"))
        records = payload["observations"]
    print(grade(records))


if __name__ == "__main__":
    main()
