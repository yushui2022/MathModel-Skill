"""Solve the campus case exactly in integer cents, independently of any Agent."""
from __future__ import annotations

import csv
import io
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent
HOURS = range(24)
SCENARIOS = ("normal", "morning", "evening")


def columns(filename, names):
    with (ROOT / "problem" / filename).open(encoding="utf-8-sig", newline="") as handle:
        rows = list(csv.DictReader(handle))
    keyed = {int(row["时段"]): row for row in rows}
    if len(rows) != 24 or keyed.keys() != set(HOURS):
        raise ValueError("Invalid input hours")
    return [[int(keyed[h][name]) for h in HOURS] for name in names]


LOAD, PV = columns("园区用电.csv", ("基础负荷", "光伏发电"))
RATE, AM, PM = columns("费率与活动.csv", ("电价", "加课增量", "活动增量"))
NET = [[a - b + c for a, b, c in zip(LOAD, PV, extra)] for extra in ([0] * 24, AM, PM)]


def demand_change(action):
    return (10 if action >= 0 else 8) * action


@lru_cache(None)
def optimum(scenarios):
    """State = stored units, cumulative charging and all running peaks.

    All scenarios share the storage cost increment, so the least expensive
    prefix dominates other paths reaching the same state. Absolute energy costs
    of the fixed base loads are added back for the terminal minimax comparison.
    """
    base = [sum(v * t for v, t in zip(NET[s], RATE)) for s in scenarios]
    states = {(4, 0, (0,) * len(scenarios)): 0}
    for h in HOURS:
        nxt = {}
        for (soc, charged, peaks), cost in states.items():
            for q in range(-2, 3):
                total = charged + max(0, q)
                if not 0 <= soc + q <= 10 or total > 12:
                    continue
                demands = [NET[s][h] + demand_change(q) for s in scenarios]
                if min(demands) < 0 or max(demands) > 95:
                    continue
                state = (soc + q, total, tuple(map(max, peaks, demands)))
                value = cost + RATE[h] * demand_change(q) + 65 * abs(q)
                if state not in nxt or value < nxt[state]:
                    nxt[state] = value
        states = nxt
    return min(value + max(e + p * 460 for e, p in zip(base, peaks))
               for (soc, _, peaks), value in states.items() if soc == 4)


def evaluate(actions, scenarios):
    if len(actions) != 24 or any(type(q) is not int or abs(q) > 2 for q in actions):
        raise ValueError("Every hour needs an integer action from -2 to 2")
    soc, charged = 4, 0
    for q in actions:
        charged += max(q, 0)
        soc += q
        if not 0 <= soc <= 10 or charged > 12:
            raise ValueError("Storage or daily charge bound exceeded")
    if soc != 4:
        raise ValueError("End-of-day inventory mismatch")
    costs, peaks = {}, {}
    for s in scenarios:
        draw = [NET[s][h] + demand_change(q) for h, q in enumerate(actions)]
        if min(draw) < 0 or max(draw) > 95:
            raise ValueError(f"Grid limit exceeded in {SCENARIOS[s]}")
        peaks[SCENARIOS[s]] = max(draw)
        costs[SCENARIOS[s]] = (sum(d * p for d, p in zip(draw, RATE)) + 460 * max(draw)
                               + 65 * sum(map(abs, actions)))
    return {"costs_cents": costs, "peaks_kw": peaks, "optimal": max(costs.values()) == optimum(scenarios)}


def grade_csv(text):
    try:
        rows = list(csv.reader(io.StringIO(text.removeprefix("\ufeff")), strict=True))
        if not rows or rows[0] != ["hour", "normal", "robust"] or len(rows) != 25:
            raise ValueError("Incorrect header or row count")
        values = {}
        for row in rows[1:]:
            if len(row) != 3 or any(not re.fullmatch(r"[+-]?\d+(?:\.0+)?", x.strip()) for x in row):
                raise ValueError("Expected three integer fields")
            h, *q = [int(x.split(".")[0]) for x in row]
            values[h] = q
        if values.keys() != set(HOURS):
            raise ValueError("Invalid hours")
    except (csv.Error, ValueError) as exc:
        return {"error": str(exc)}
    result = {}
    for i, (name, scenarios) in enumerate((("normal", (0,)), ("robust", (0, 1, 2)))):
        try:
            result[name] = evaluate([values[h][i] for h in HOURS], scenarios)
        except ValueError as exc:
            result[name] = {"error": str(exc), "optimal": False}
    return result


def references():
    base = sum(p * x for p, x in zip(RATE, NET[0])) + 460 * max(NET[0])
    return (base, optimum((0,)), optimum((0, 1, 2)))


if __name__ == "__main__":
    print("Required amounts in cents", references())
