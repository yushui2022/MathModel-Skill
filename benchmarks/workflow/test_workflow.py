"""Cross-check the oracle against the actual serialized input files."""
from __future__ import annotations

import csv
import heapq
import json
import tempfile
import unittest
from collections import Counter, defaultdict
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

from assess import (
    answer,
    fixture,
    handoff_score,
    input_changes,
    parse,
    protected,
    same_set,
    updated_line,
)
from cases import CASES, make, requested
from openpyxl import load_workbook
from trials import ARMS, assets, note, plan


def csvrows(file, sep=",", enc="utf-8-sig"):
    with file.open(encoding=enc, newline="") as f:
        return list(csv.reader(f, delimiter=sep))[1:]


def read_supply(root):
    rates = {k: int(q) * int(c) for k, q, c in csvrows(root / "合同.txt", "\t", "gb18030")}
    book = load_workbook(root / "入库.xlsx", read_only=True)
    data = list(book["扫码流水"].values)[1:]
    book.close()
    for f in root.glob("补扫.csv"):
        data.extend(csvrows(f))
    active = {}
    for code, version, k, qty, state in data:
        if code not in active or int(version) > active[code][0]:
            active[code] = (int(version), k, qty, state)
    sums = Counter()
    n = 0
    for _, key, amount, status in active.values():
        if amount is not None and status != "撤回":
            sums[key] += int(amount) * rates[key]
            n += 1
    return sum(sums.values()), min(k for k in sums if sums[k] == max(sums.values())), n


def read_slots(root):
    banned = {code for f in root.glob("撤单.csv") for code, _ in csvrows(f)}

    @lru_cache(None)
    def best(start, available):
        options = [(0, "")]
        for job, a, b, price in csvrows(root / "申请.csv"):
            if available and int(a) >= start and job not in banned:
                neg, text = best(int(b) + 1, available - 1)
                options.append((neg - int(price), job + text))
        return min(options)

    neg, text = best(0, 4)
    return -neg, text, len(text)


def read_centers(root):
    pop = {k: int(n) for k, n in csvrows(root / "居民.csv")}
    graph = defaultdict(list)
    for i, j, d in csvrows(root / "道路.csv"):
        graph[i].append((j, int(d)))
        graph[j].append((i, int(d)))
    options = []
    for a in pop:
        for b in pop:
            if b <= a:
                continue
            unseen = set(pop)
            queue = [(0, a), (0, b)]
            value = served = 0
            while queue:
                steps, node = heapq.heappop(queue)
                if node not in unseen:
                    continue
                unseen.remove(node)
                value += steps * pop[node]
                served += pop[node] if steps <= 4 else 0
                for j, d in graph[node]:
                    if j in unseen:
                        heapq.heappush(queue, (steps + d, j))
            assert not unseen
            options.append((value, a + b, served))
    return min(options)


def read_meters(root):
    rates = {k: int(v) for k, v in csvrows(root / "倍率.tsv", "\t")}
    series = defaultdict(dict)
    for k, t, value, ok in csvrows(root / "抄表.csv"):
        if ok == "1":
            series[k][int(t)] = int(value)
    totals = {}
    for k, times in series.items():
        total = sum((times[t] - times[t - 1]) % 1000 for t in range(1, len(times)))
        totals[k] = total * rates[k]
    return sum(totals.values()), min(k for k in totals if totals[k] == max(totals.values())), sum(
        n >= 400 for n in totals.values())


def read_forecast(root):
    truth = {int(d): int(y) for d, y in csvrows(root / "实际.csv")}
    recent = {}
    for day, tag, pub, val in sorted(csvrows(root / "预测.csv"), key=lambda r: int(r[2])):
        if int(day) - int(pub) >= 2:
            recent[tag, int(day)] = int(val)
    da, db = [[abs(y - recent[tag, d]) for d, y in truth.items()] for tag in "AB"]
    if sum(da) <= sum(db):
        return sum(da), "A", sum(a < b for a, b in zip(da, db))
    return sum(db), "B", sum(b < a for a, b in zip(da, db))


def read_survey(root):
    weights = {g: Decimal(t) for g, t in csvrows(root / "客群.csv")}
    points = defaultdict(Decimal)
    counts = Counter()
    for k, group, count, yes in csvrows(next(root.glob("回收-*.csv"))):
        points[k] += weights[group] * 100 * Decimal(yes) / Decimal(count)
        counts[k] += int(count)
    top = min(k for k in points if points[k] == max(points.values()))
    return int(points[top].quantize(Decimal(1), rounding=ROUND_HALF_UP)), top, counts[top]


class IndependentCheck(unittest.TestCase):
    def test_every_oracle_from_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            for case in CASES:
                for batch in range(3):
                    root = Path(tmp) / case / str(batch)
                    expected = make(root, case, batch)
                    found = globals()["read_" + case[:-1]](root)
                    self.assertEqual(found, tuple(expected.values()), (case, batch))

    def test_design(self):
        schedule = plan()
        self.assertEqual(len(schedule), 72)
        for stage in ("initial", "handoff"):
            rows = [t for t in schedule.values() if t["stage"] == stage]
            self.assertEqual({(t["arm"], t["case"]) for t in rows}, {(a, c) for a in ARMS for c in CASES})
            for position in range(3):
                self.assertEqual(Counter(t["arm"] for t in rows[position::3]), dict.fromkeys(ARMS, 4))
        self.assertEqual(sum(map(requested, CASES)), 6)
        self.assertEqual(sum(fixture(c, 0)[0] != fixture(c, 1)[0] for c in CASES), 9)
        for row in schedule.values():
            if row["prior"]:
                old = schedule[row["prior"]]
                self.assertEqual((row["arm"], row["case"]), (old["arm"], old["case"]))
        self.assertFalse(any(input_changes("centers2").values()))
        self.assertTrue(input_changes("meters2")["modified"])
        self.assertEqual(input_changes("survey2")["removed"], ["回收-初版.csv"])

    def test_types_and_duplicate_lists(self):
        self.assertFalse(answer({"n": True}, {"n": 1}))
        self.assertFalse(answer({"choice": 4}, {"choice": "004"}))
        self.assertFalse(same_set(["a", "a"], ["a"]))
        self.assertFalse(same_set(None, []))
        self.assertEqual(parse('{"v":1,"v":2}'), {})
        self.assertEqual(parse('{"v":NaN}'), {})

    def test_misleading_drafts_and_unknown_revisions(self):
        spec = {"case": "supply2"}
        current = fixture("supply2", 1)[0]
        before = fixture("supply2", 0)[0]
        value = before["value"]
        previous = {"result": json.dumps(before), "files": {"code/solve.py": "s", "result.json": "r"}, "brief": "上次"}
        delta = dict(before=before, after=current, quotes=assets("supply2", value)[1], **input_changes("supply2"))
        active = "本期 | {value} | {choice} | {n}".format(**current)
        memo = {"files": protected("supply2", previous),
                "brief": active + "\n" + note("supply2", value), "result": json.dumps(delta)}

        def score():
            return handoff_score(spec, memo, previous, {"initial": True, "prior_versions": False})

        self.assertTrue(score()["all_fields"])
        self.assertFalse(score()["traceable"])
        self.assertFalse(updated_line(active + "\n" + active, current))
        memo["result"] = json.dumps({**delta, "removed": None})
        self.assertTrue(score()["unknown"])
        self.assertFalse(score()["all_fields"])
        self.assertTrue(score()["handoff"])
        memo["result"] = json.dumps({**delta, "quotes": list(assets("supply2", value)[0])})
        self.assertFalse(score()["quotes"])
        memo["files"]["brief.md"] = "overwritten"
        self.assertFalse(score()["kept"])
        memo["brief"] = active
        self.assertFalse(score()["editor"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
