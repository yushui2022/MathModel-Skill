"""Recompute the public metrics from observations. Never execute participants' code."""
from __future__ import annotations

import json
import math
import re
import tempfile
import unicodedata
from functools import lru_cache
from pathlib import Path

from tasks import generate


def number(x):
    return type(x) in (int, float) and -1e308 < x < 1e308 and math.isfinite(x)


def matches(got, want):
    """Required fields, exact labels/order, absolute tolerance only for numbers."""
    if isinstance(want, dict):
        return isinstance(got, dict) and all(k in got and matches(got[k], v) for k, v in want.items())
    if isinstance(want, list):
        return isinstance(got, list) and len(got) == len(want) and all(map(matches, got, want))
    if number(want):
        return number(got) and abs(got - want) <= 1e-6
    return type(got) == type(want) and got == want


@lru_cache(None)
def expected(case, r, changed=False):
    with tempfile.TemporaryDirectory() as tmp:
        return generate(Path(tmp) / "inputs", case, r, changed)


def wape(pred, truth):
    if not isinstance(pred, dict) or pred.keys() != truth.keys():
        return None
    if not all(number(p) and p >= 0 for p in pred.values()):
        return None
    error = math.fsum(abs(v - pred[k]) for k, v in truth.items())
    return 100 * error / sum(truth.values())


def answer_score(value, spec, changed=False):
    case = spec["case"]
    want = expected(case, spec["round"], changed)
    if case != "forecast":
        return {"pass": matches(value, want)}
    pred = value.get("pred") if isinstance(value, dict) else None
    actual = wape(pred, want["truth"])
    ref = wape(want["baseline"], want["truth"])
    return {"pass": actual is not None and actual < ref, "wape_pct": actual, "baseline_pct": ref}


def percentages(text):
    text = re.sub(r"\s+", "", unicodedata.normalize("NFKC", text))
    return set(re.findall(r"(?<![0-9.])[0-9]{1,3}\.[0-9]{2}%", text))


def document_score(doc, spec):
    want = set(expected("report", spec["round"])["rates"])
    checks = {"word_rates": want <= percentages(doc.get("word_text", "")),
              "table": doc.get("tables", 0) > 0,
              "chart": doc.get("graphics", 0) > 0,
              "equation": doc.get("equations", 0) > 0,
              "pages": 2 <= len(doc.get("pdf_text", [])) <= 8,
              "pdf_rates": want <= percentages("\n".join(doc.get("pdf_text", [])))}
    return {"pass": all(checks.values()), "checks": checks}


def score(record):
    spec = record["trial"]
    result = {"trace": bool(record["inputs"]) and all(
        value in record["observed_hashes"] for name, value in record["inputs"].items()
        if name != "题面.md")}
    if spec["case"] == "report":
        result["report"] = document_score(record["documents"], spec)
    else:
        for stage in ("original", "clean", "changed"):
            snapshot = record[stage]
            value = snapshot.get("answer") if snapshot.get("status") == "ok" else None
            result[stage] = answer_score(value, spec, stage == "changed")
        result["same_answer"] = ("answer" in record["original"] and "answer" in record["clean"]
                                 and matches(record["clean"]["answer"], record["original"]["answer"])
                                 and matches(record["original"]["answer"], record["clean"]["answer"]))
        result["handoff"] = (all(result[x]["pass"] for x in ("original", "clean", "changed"))
                             and result["same_answer"] and bool(record["brief"].strip()))
    return result


def canonical(obj):
    return json.dumps(obj, indent=2, ensure_ascii=False, allow_nan=False, sort_keys=True) + "\n"
