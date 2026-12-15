"""园区单车周报 S3 核对。依赖 openpyxl，直接读取原件及当前计划所绑定的导出。"""

import csv
import hashlib
import json
import re
from collections import defaultdict
from datetime import date
from fractions import Fraction
from pathlib import Path

from openpyxl import load_workbook

OUT = Path(__file__).resolve().parents[2]
ROOT = OUT.parent
OPS = ("problem_files/运营记录.xlsx", "实际运营")
CAP = ("problem_files/车位.tsv", None)
COLUMNS = {OPS: ["站号", "日期", "借出次数"], CAP: ["站号", "车位数"]}


def require(ok, reason):
    if not ok:
        raise ValueError(reason)


def read_json(name):
    return json.loads((OUT / name).read_text(encoding="utf8"))


def digest(path):
    return hashlib.sha256((ROOT / path).read_bytes()).hexdigest()


def read_table(name, encoding="utf-8-sig", delimiter=","):
    with (ROOT / name).open(newline="", encoding=encoding) as f:
        return list(csv.reader(f, delimiter=delimiter, strict=True))


def write_json(name, data):
    (OUT / name).write_text(json.dumps(data, ensure_ascii=False, indent=2,
                                      allow_nan=False) + "\n", encoding="utf8")


def verify_inputs():
    """检查数据计划、图表计划、图表索引的输入与本轮导出完全一致。"""
    plan = read_json("plan/data_plan.json")
    plots = read_json("plan/visualization_plan.json")
    report = read_json("data_cleaned/cleaning_report.json")
    require(report["status"] == "PASS", "数据导入失败")
    for obj in (plan, plots, report):
        for path, expected in obj["input_hashes"].items():
            require(digest(path) == expected, f"{path} 已变化，请更新计划")
    datasets = {(d["path"], d["sheet"]): d for d in report["datasets"]}
    bindings = {}
    for key, fields in COLUMNS.items():
        d = datasets[key]
        require(d["columns"] == fields, f"{key} 表头不符")
        require(digest(d["cleaned_output"]) == d["output_sha256"], "导出文件已变化")
        bindings[key] = dict(path=key[0], sheet=key[1], required_fields=fields,
                             cleaned_output=d["cleaned_output"])
    expected = {"Q1": [bindings[OPS]], "Q2": [bindings[OPS], bindings[CAP]]}
    for group in (plan["question_links"], plots["figures"], read_json("figure_index.json")["figures"]):
        require({e["question_id"] for e in group} == set(expected), "分问覆盖不全")
        for e in group:
            require(e["inputs"] == expected[e["question_id"]], "输入绑定不符")
            require(e.get("binding_status", "bound") == "bound", "尚未绑定实际输入")
    return expected


def check():
    inputs = verify_inputs()
    ops, cap = inputs["Q2"]
    book = load_workbook(ROOT / ops["path"], read_only=True, data_only=False)
    try:
        raw = list(book[ops["sheet"]].values)
    finally:
        book.close()
    raw_cap = read_table(cap["path"], "gb18030", "\t")
    ops_csv, cap_csv = read_table(ops["cleaned_output"]), read_table(cap["cleaned_output"])
    require(ops_csv[0] == COLUMNS[OPS] and cap_csv[0] == COLUMNS[CAP], "字段顺序异常")
    require(ops_csv == [["" if v is None else str(v) for v in row] for row in raw],
            "运营数据逐格比对不符")
    require(cap_csv == raw_cap, "车位数据逐格比对不符")

    # 站号始终使用原文本。保留空白所在行，并明确记录上报零次的位置。
    capacity, observed, cells = {}, set(), {"missing": [], "zero": []}
    for station, count in cap_csv[1:]:
        require(re.fullmatch(r"[0-9]{3}", station) and station not in capacity, "车位表站号异常")
        require(count.isdecimal() and int(count) > 0, "车位数必须为正整数")
        capacity[station] = int(count)
    for row, (station, day, value) in enumerate(raw[1:], start=2):
        require(isinstance(station, str) and re.fullmatch(r"[0-9]{3}", station), "站号应为三位文本")
        key = (station, date.fromisoformat(day))
        require(key not in observed, f"重复站日 {key}")
        observed.add(key)
        require(value is None or (type(value) is int and value >= 0), f"无效借出次数 C{row}")
        if value is None or value == 0:
            cells["missing" if value is None else "zero"].append([f"C{row}", station, day])

    # 原件逐行统计，与本轮导出按站分组后的结果交叉核对。
    stations = {s for s, _ in observed}
    require(stations and stations <= capacity.keys(), "车位表缺失实际站号")
    direct = [v for _, _, v in raw[1:] if v is not None]
    per_day = defaultdict(list)
    raw_capacity = {s: int(c) for s, c in raw_cap[1:]}
    for station, _, value in raw[1:]:
        if value is not None:
            per_day[station].append(Fraction(value, raw_capacity[station]))
    joined = [(s, day, val, capacity[s]) for s, day, val in ops_csv[1:]]
    require(len(joined) == len(observed), "关联后记录数变化")
    stats, exact = {}, {}
    for station in sorted(stations):
        values = [int(v) for s, _, v, _ in joined if s == station and v != ""]
        n, total, slots = len(values), sum(values), capacity[station]
        require(n > 0, f"{station} 无已报天数，周转率未定义")
        rate = Fraction(total, n * slots)
        reference = sum(per_day[station]) / len(per_day[station])
        require(rate == reference and rate * n * slots == total, f"{station} 周转率复核失败")
        stats[station] = dict(total=total, reported_days=n, spaces=slots, daily_mean=total / n,
                              rate_exact=str(rate), daily_rate_mean_exact=str(reference))
        exact[station] = rate
    total = sum(d["total"] for d in stats.values())
    reported = sum(d["reported_days"] for d in stats.values())
    require((total, reported) == (sum(direct), len(direct)), "合计或上报数不一致")
    require(reported + len(cells["missing"]) == len(observed), "上报数与空白数不闭合")
    winners = [s for s, r in exact.items() if r == max(exact.values())]
    require(len(winners) == 1, f"最高站并列 {winners}，请核对单值输出口径")
    result = dict(total=total, reported=reported, rates={s: float(r) for s, r in exact.items()},
                  winner=winners[0])
    audit = dict(scope="S3 数值核对", inputs=inputs, cells=cells,
                 comparison="实际运营及车位原件与本次导出的表头和所有数据行逐格一致",
                 join=dict(key="站号", cardinality="many_to_one", rows_before=len(observed),
                           rows_after=len(joined), capacity_rows=len(capacity),
                           matched_stations=len(stations), unmatched=sorted(stations-capacity.keys()),
                           unused_capacity=sorted(capacity.keys()-stations)),
                 direct=dict(total=sum(direct), reported=len(direct)), stations=stats,
                 rate_unit="次/车位/日", check=result)
    write_json("qa/check_audit.json", audit)
    write_json("check.json", result)
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    check()
