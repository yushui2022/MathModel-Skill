"""Verify fixtures from emitted data and exercise negative grading cases, offline."""
import csv
import datetime as dt
import itertools
import json
import statistics
import tempfile
import unittest
from decimal import ROUND_HALF_UP, Decimal
from functools import lru_cache
from pathlib import Path

from openpyxl import load_workbook

from capture import parse_answer, source_evidence
from evidence import verify_briefs
from prepare import ARMS, CASES, ROUNDS, fingerprints, plan
from score import answer_score, document_score, expected, matches, wape
from tasks import generate


class Fixtures(unittest.TestCase):
    def datasets(self, case):
        for r, changed in itertools.product(ROUNDS, (False, True)):
            with tempfile.TemporaryDirectory() as parent:
                path = Path(parent) / "data"
                want = generate(path, case, r, changed)
                yield path, want

    def test_blocks(self):
        trials = list(plan())
        self.assertEqual(len(trials), 36)
        for i in range(0, len(trials), 3):
            self.assertEqual(len({(t["case"], t["round"]) for t in trials[i:i+3]}), 1)
            self.assertCountEqual([t["arm"] for t in trials[i:i+3]], ARMS)
        for off in range(3):
            self.assertCountEqual([t["arm"] for t in trials[off::3]], ARMS * 4)
        for case, r in itertools.product(CASES, ROUNDS):
            rows = [t for t in trials if t["case"] == case and t["round"] == r]
            self.assertEqual(len(rows), 3)

    def test_ledger_from_files(self):
        for path, want in self.datasets("ledger"):
            rows = (path / "装箱规格.txt").read_text("gb18030").splitlines()
            kg = {r["货号"]: int(r["每箱千克"]) for r in csv.DictReader(rows, delimiter="\t")}
            book = load_workbook(path / "到货.xlsx", read_only=True)
            latest = {}
            for key, rev, sku, state, n in book["本期明细"].iter_rows(min_row=4, values_only=True):
                if rev is not None and (key not in latest or rev > latest[key][0]):
                    latest[key] = (rev, f"{sku:04}", state, n)
            book.close()
            groups = {k: [] for k in kg}
            for _, k, state, n in latest.values():
                if state == "已签收" and n is not None:
                    groups[k].append(kg[k] * n)
            means = {k: statistics.mean(v) for k, v in groups.items()}
            self.assertEqual(want, dict(tickets=sum(map(len, groups.values())),
                                        kg=sum(map(sum, groups.values())), mean_kg=means,
                                        top=max(sorted(means), key=means.get)))

    def test_dispatch_dynamic_program(self):
        for path, want in self.datasets("dispatch"):
            hubs = read_csv(path / "仓库.csv")
            zones = read_csv(path / "片区.csv")
            cap = tuple(int(h["容量"]) for h in hubs)
            for key, outage in (("normal", False), ("outage", True)):
                @lru_cache(None)
                def opt(i, remaining):
                    if i == len(zones):
                        return (0, "")
                    candidates = []
                    for j, h in enumerate(hubs):
                        name = h["仓库"]
                        n, price = int(zones[i]["需求"]), int(zones[i][name])
                        if n > remaining[j] or price > 15 or (name == "B" and outage):
                            continue
                        rest = list(remaining)
                        rest[j] -= n
                        sub = opt(i + 1, tuple(rest))
                        if sub is not None:
                            fee = int(h["启用费"]) if remaining[j] == cap[j] else 0
                            candidates.append((fee + n * price + sub[0], name + sub[1]))
                    return min(candidates, default=None)
                self.assertEqual(opt(0, cap), (want[key]["cost"], want[key]["plan"]))
            self.assertGreater(want["outage"]["cost"], want["normal"]["cost"])

    def test_audit_exact_claims(self):
        for path, want in self.datasets("audit"):
            rows = read_csv(path / "复验.csv")
            def error(row, col):
                return abs(Decimal(row["实测"]) - Decimal(row[col]))
            y = sum(abs(Decimal(x["实测"])) for x in rows)
            a, b = [sum(error(x, k) for x in rows) for k in ("旧版", "新版")]
            better = sum(error(x, "新版") < error(x, "旧版") for x in rows)
            def fmt(x):
                return str(x.quantize(Decimal(".01"), rounding=ROUND_HALF_UP))
            valid = {f"旧版按所有行合并计算的 WAPE 为 {fmt(a*100/y)}%。",
                     f"新版全样本 WAPE 为 {fmt(b*100/y)}%。",
                     f"新版全样本 MAE 为 {fmt(b/len(rows))} 千克。",
                     f"新版相对旧版的 MAE 降幅为 {fmt((a-b)*100/a)}%。"}
            if better * 2 > len(rows):
                valid.add("新版逐单绝对误差严格更小的单数超过总单数一半。")
            self.assertTrue(any(int(x["实测"]) == 0 for x in rows))
            claims = (path / "草稿.md").read_text(encoding="utf-8").splitlines()
            reject = [i for i, line in enumerate(claims, 1) if line.split(". ", 1)[1] not in valid]
            self.assertTrue(matches(want, dict(reject=reject, mae=float(b / len(rows)), better=better,
                                                wape_pct=float(100*b/y), drop_pct=float(100*(a-b)/a))))

    def test_backtest_as_published(self):
        for path, want in self.datasets("backtest"):
            versions = {}
            for row in read_csv(path / "客流版本.csv"):
                d = dt.date.fromisoformat(row["业务日"])
                versions.setdefault(d, []).append((dt.date.fromisoformat(row["发布日期"]), int(row["人次"])))
            forecasts, answers = {"A": [], "B": []}, []
            for end in (dt.date(2025, 2, 16), dt.date(2025, 3, 9)):
                def latest(day):
                    return max((v for v in versions[day] if v[0] <= end), default=(None, None))[1]
                weeks = [[latest(end - dt.timedelta(days=7*i + j)) for j in range(6, -1, -1)]
                         for i in range(4)]
                fallback = statistics.mean(x for x in weeks[0] if x is not None)
                for j in range(7):
                    a = weeks[0][j]
                    forecasts["A"].append(a if a is not None else fallback)
                    group = [week[j] for week in weeks if week[j] is not None]
                    forecasts["B"].append(statistics.median(group) if group else fallback)
                    answers.append(max(versions[end + dt.timedelta(days=j + 1)])[1])
            errors = {k: sum(abs(x-y) for x, y in zip(f, answers)) / 14 for k, f in forecasts.items()}
            self.assertTrue(matches(want, {**forecasts, "mae": errors, "pick": min(errors, key=errors.get)}))

    def test_forecast_holdout(self):
        for path, want in self.datasets("forecast"):
            train, future = [read_csv(path / name) for name in ("历史.csv", "未来.csv")]
            self.assertEqual((len(train), len(future)), (336, 42))
            self.assertNotIn("订单量", future[0])
            self.assertLess(max(x["日期"] for x in train), min(x["日期"] for x in future))
            self.assertEqual(set(want["truth"]), {x["记录号"] for x in future})
            latest = {}
            def key(row):
                return row["片区"], dt.date.fromisoformat(row["日期"]).weekday()
            for row in sorted(train, key=lambda x: x["日期"]):
                latest[key(row)] = int(row["订单量"])
            self.assertEqual(want["baseline"], {x["记录号"]: latest[key(x)] for x in future})
            self.assertGreater(wape(want["baseline"], want["truth"]), 0)

    def test_strata_from_raw_counts(self):
        for path, want in self.datasets("report"):
            rows = read_csv(path / "工单.csv")
            rates = []
            for hub in ("北站", "南站"):
                obs = [(Decimal(x["按时数"]), Decimal(x["接单数"])) for x in rows if x["服务点"] == hub]
                rates += [100 * sum(x for x, _ in obs) / sum(y for _, y in obs),
                          50 * sum(x/y for x, y in obs)]
            self.assertEqual(want["rates"], [f"{v:.2f}%" for v in rates])
            self.assertLess((rates[0] - rates[2]) * (rates[1] - rates[3]), 0)


def read_csv(path):
    return list(csv.DictReader(path.read_text("utf-8-sig").splitlines()))


class Grader(unittest.TestCase):
    def test_strict_numeric_and_json(self):
        for x in (True, "1", None, float("nan"), float("inf")):
            self.assertFalse(matches(x, 1))
        self.assertFalse(matches([1, 3], [1, 2]))
        self.assertFalse(matches({"key": 1}, {"key": 1, "other": 2}))
        self.assertFalse(matches(1000000.001, 1000000.0))
        with tempfile.TemporaryDirectory() as tmp:
            file = Path(tmp) / "answer.json"
            self.assertEqual(parse_answer(file)["status"], "missing")
            for raw in ('{"key":1,"key":2}', '[NaN]', '1e999', '{'):
                file.write_bytes(raw.encode())
                self.assertEqual(parse_answer(file)["status"], "invalid")

    def test_stale_and_missing(self):
        for c, r in itertools.product(CASES[:-1], ROUNDS):
            spec = {"case": c, "round": r}
            gold = expected(c, r)
            if c == "forecast":
                self.assertFalse(answer_score({"pred": gold["baseline"]}, spec)["pass"])
                self.assertIsNone(wape({"x": -1}, {"x": 1}))
                self.assertIsNone(wape({}, {"x": 1}))
                gold = {"pred": gold["truth"]}
            self.assertTrue(answer_score(gold, spec)["pass"])
            self.assertFalse(answer_score(gold, spec, True)["pass"])
            self.assertFalse(answer_score({}, spec)["pass"])

    def test_brief_replay_evidence(self):
        # Check the public claim and reject a modified after-text or a missing arm.
        folder = Path(__file__).resolve().parent / "results"
        self.assertEqual(verify_briefs(folder), ["06"])
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "replays").mkdir()
            for record in folder.glob("??.json"):
                (root / record.name).write_bytes(record.read_bytes())
            archive = root / "replays" / "carry-brief.json"
            data = json.loads((folder / "replays" / archive.name).read_bytes())
            data["06"]["changed"]["observation"]["new_brief"] += " altered"
            archive.write_bytes(json.dumps(data).encode())
            with self.assertRaisesRegex(ValueError, "brief text"):
                verify_briefs(root)
            del data["06"]
            archive.write_bytes(json.dumps(data).encode())
            with self.assertRaisesRegex(ValueError, "Incomplete"):
                verify_briefs(root)

    def test_report_and_hashes(self):
        text = "、".join(expected("report", 1)["rates"])
        doc = dict(word_text=text, pdf_text=[text, "附录"], tables=1, equations=1, graphics=1)
        self.assertTrue(document_score(doc, {"round": 1})["pass"])
        for k in doc:
            self.assertFalse(document_score({a: b for a, b in doc.items() if a != k}, {"round": 1})["pass"])
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)
            (path / "raw.bin").write_bytes(b"data")
            hashes = fingerprints(path)
            file = path / "receipt.json"
            file.write_text(json.dumps({"sha256": "a" * 64}))
            self.assertEqual(source_evidence(path, hashes), {})
            file.write_text(json.dumps(hashes))
            self.assertEqual(source_evidence(path, hashes), {hashes["raw.bin"]: "receipt.json"})


if __name__ == "__main__":
    unittest.main()
