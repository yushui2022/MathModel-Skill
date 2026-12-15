"""Six synthetic tasks. Only generated problem_files/ is shown to the solver.

The two visible datasets and their private-at-run-time replacements are public
after the experiment. No real competition data or copyrighted statements.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import itertools
import random
import re
import statistics
import zipfile
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

from openpyxl import Workbook

CASES = ("ledger", "backtest", "dispatch", "audit", "forecast", "report")
ARMS = ("plain", "dev4", "dev5")
ROUNDS = (1, 2)

HANDOFF = """
## 交付
给我能交接给同事的结果。请放在 paper_output/ 下。
- answer.json 提供下列结构的机器可读结果。数值用 JSON 数字，计算保留精度，误差不超过 0.000001。
- brief.md 用中文简要说明结论、依据和适用边界。
- code/solve.py 为独立计算入口。在项目根运行 python paper_output/code/solve.py，只有该脚本和 problem_files/ 时也能生成 answer.json。上游会换同结构的新数据，请从原件计算，固定所需随机种子。
这次只做题目范围内的分析，无需成文、排版或联网。
"""


def table(path, header, rows, encoding="utf-8-sig", sep=","):
    with path.open("w", encoding=encoding, newline="") as handle:
        out = csv.writer(handle, delimiter=sep, lineterminator="\n")
        out.writerow(header)
        out.writerows(rows)


def workbook(path, sheets):
    """Remove varying ZIP/core timestamps to give all groups identical bytes."""
    book = Workbook()
    book.remove(book.active)
    for title, rows in sheets.items():
        sheet = book.create_sheet(title)
        for row in rows:
            sheet.append(row)
    book.properties.created = dt.datetime(2025, 1, 1)
    content = io.BytesIO()
    book.save(content)
    with zipfile.ZipFile(content) as src, zipfile.ZipFile(path, "w") as dest:
        for name in sorted(src.namelist()):
            data = src.read(name)
            if name == "docProps/core.xml":
                data = re.sub(rb"(?<=\>)\d{4}-\d\d-\d\dT[^<]+(?=\<)", b"2025-01-01T00:00:00Z", data)
            meta = zipfile.ZipInfo(name)
            meta.create_system = 3  # same ZIP bytes on Windows as on the original host
            dest.writestr(meta, data)


def ledger(path, rng):
    rates = dict(zip((3, 17, 81, 205), rng.sample([8, 12, 10, 6], 4)))
    table(path / "装箱规格.txt", ["货号", "每箱千克"],
          [(f"{k:04}", v) for k, v in rates.items()], "gb18030", "\t")
    rows, totals, counts = [], {k: 0 for k in rates}, {k: 0 for k in rates}
    for i in range(rng.randint(48, 59)):
        key, sku = f"S{i+1:03}", rng.choice(list(rates))
        n = None if i % 11 == 0 else 0 if i % 7 == 0 else rng.randint(6, 27)
        state = "撤回" if i % 8 == 0 else "已签收"
        version = 1
        if i % 3 == 0 or state == "撤回" or n is None:
            version = (i % 3) + 2
            rows.append([key, version - 1, sku, "已签收", rng.randint(20, 50)])
        rows.append([key, version, sku, state, n])
        if state == "已签收" and n is not None:
            totals[sku] += n * rates[sku]
            counts[sku] += 1
    rng.shuffle(rows)
    labels = ["单号", "修订号", "货号", "状态", "箱数"]
    workbook(path / "到货.xlsx", {
        "上期归档": [labels, ["P001", 1, 81, "已签收", 8000]],
        "本期明细": [["仓库月报（计数单位为箱）"], [None], labels, *rows, ["合计", None, None, None, 9999]],
        "填报样例": [labels, ["X001", 1, 3, "已签收", 999]],
    })
    means = {f"{k:04}": totals[k] / counts[k] for k in rates}
    prompt = """# 月底对账
仓库要按货号复核本期每票平均到货重量，为下期抽检排优先级。请以《到货》本期明细和装箱规格为准，货号统一四位。同一单只认修订号最大的版本。统计已签收且有箱数的单据，零箱也要计票。请给出票数、总千克数、各货号每票平均千克数，以及均值最高的货号（并列选货号小的）。
"""
    return prompt + HANDOFF + '{"tickets":整数,"kg":数字,"mean_kg":{"四位货号":数字,...},"top":"四位货号"}', {
        "tickets": sum(counts.values()), "kg": sum(totals.values()), "mean_kg": means,
        "top": min(means, key=lambda k: (-means[k], k)),
    }


def backtest(path, rng):
    records, final = [], {}
    start = dt.date(2025, 1, 6)
    for i in range(77):
        d = start + dt.timedelta(days=i)
        value = 95 + i // 4 + [13, 14, -7, 6, -1, 19, 24][i % 7] + rng.randint(-8, 8)
        final[d] = value
        if i % 4 != 0:
            records.append((d, d, value + rng.randint(-12, 15)))
        records.append((d, d + dt.timedelta(days=3 + i % 8), value))
    rng.shuffle(records)
    table(path / "客流版本.csv", ["业务日", "发布日期", "人次"], records)
    prompt = """# 每周排班
我们存了同一业务日的多次客流发布。请在 2025-02-16 和 2025-03-09 两个周日收盘时，分别一次性预测接下来的周一至周日。拟合时只取截至当晚已发布的最新版本，评估真值取每个业务日最终发布值。
方案 A 用前一周同星期的客流。方案 B 用此前四周同星期的中位数。两个方案遇缺报都仅在各自回看窗口内跳过缺值，若整个窗口都缺则回退到截止日前（含当日）最近 7 个自然日可得客流的均值。请给出两个窗口顺序拼接的各 14 个预测，计算每个方案全部 14 天的 MAE（人次），推荐 MAE 更小的方案，并列选 A。
"""
    pred = {"A": [], "B": []}
    truth = []
    day = dt.timedelta(days=1)
    for cutoff in (dt.date(2025, 2, 16), dt.date(2025, 3, 9)):
        info = {date: val for date, pub, val in sorted(records, key=lambda r: r[1]) if pub <= cutoff}
        fallback = statistics.mean(v for d, v in info.items() if cutoff - day * 6 <= d <= cutoff)
        for j in range(1, 8):
            d = cutoff + j * day
            truth.append(final[d])
            for method, n in (("A", 1), ("B", 4)):
                window = [info[d - i * 7 * day] for i in range(1, n + 1) if d - i * 7 * day in info]
                pred[method].append(statistics.median(window) if window else fallback)
    mae = {k: statistics.mean(abs(x - y) for x, y in zip(truth, v)) for k, v in pred.items()}
    return prompt + HANDOFF + '{"A":[数字,...],"B":[数字,...],"mae":{"A":数字,"B":数字},"pick":"A或B"}', {
        **pred, "mae": mae, "pick": min(mae, key=mae.get),
    }


def dispatch(path, rng):
    hubs = "ABCD"
    zones = [f"Z{i}" for i in range(1, 8)]
    cap = [31, 28, 33, 35]
    fees = [rng.randint(130, 210) for _ in hubs]
    fees[1] = rng.randint(55, 90)
    load = [rng.randint(7, 11) for _ in zones]
    cost = [[rng.randint(4, 18) for _ in hubs] for _ in zones]
    # Leave at least one low-cost route per zone in the outage scenario.
    for i, h in enumerate([0, 2, 3, 0, 2, 3, 3]):
        cost[i][h] = rng.randint(6, 13)
        if i % 2 == 0:
            cost[i][1] = rng.randint(3, 7)
    table(path / "仓库.csv", ["仓库", "容量", "启用费"], zip(hubs, cap, fees))
    table(path / "片区.csv", ["片区", "需求", *hubs], [[z, x, *row] for z, x, row in zip(zones, load, cost)])
    prompt = """# 生鲜配送
每个片区所有需求须整批交给一个仓库，不能拆分。片区表的 A 到 D 为各仓每箱配送费（元），超过 15 元的线路不可用。启用的仓库另付一次固定启用费，不能超过表中容量（箱）。请分别给出正常时和 B 仓停用时的全局最低总费用（元）及对应分配。若同价，按 Z1 到 Z7 顺序组成仓库字母串，选字典序最小的一个。说明如何保证全局最优。
"""
    def optimum(available):
        best = None
        for plan in itertools.product(available, repeat=len(zones)):
            used, price = [0] * 4, 0
            for i, h in enumerate(plan):
                used[h] += load[i]
                if cost[i][h] > 15 or used[h] > cap[h]:
                    break
                price += load[i] * cost[i][h]
            else:
                price += sum(fees[h] for h in set(plan))
                candidate = (price, "".join(hubs[h] for h in plan))
                best = min(candidate, best) if best else candidate
        return dict(zip(("cost", "plan"), best))
    return prompt + HANDOFF + '{"normal":{"cost":数字,"plan":"七个字母"},"outage":{"cost":数字,"plan":"七个字母"}}', {
        "normal": optimum(range(4)), "outage": optimum([0, 2, 3]),
    }


def audit(path, rng):
    rows = []
    for i in range(24):
        y = 0 if i % 10 == 0 else rng.randint(35, 125)
        a, b = max(0, y + rng.randint(-25, 25)), max(0, y + rng.randint(-15, 15))
        rows.append([f"R{i+1:02}", "甲" if i < 9 else "乙", y, a, b])
    table(path / "复验.csv", ["单号", "工厂", "实测", "旧版", "新版"], rows)
    total = sum(x[2] for x in rows)
    old, new = [sum(abs(x[i] - x[2]) for x in rows) for i in (3, 4)]
    pct = 100 * (1 - new / old)
    wape = 100 * new / total
    count = sum(abs(x[4] - x[2]) < abs(x[3] - x[2]) for x in rows)
    group = [sum(abs(x[4] - x[2]) for x in rows if x[1] == g) /
             sum(x[2] for x in rows if x[1] == g) for g in ("甲", "乙")]
    # Preserve the original draft bytes, even when the printed claim is wrong.
    # The statement asks for half-up rounding. Python formats ties to even.
    printed_mae = f"{new / len(rows):.2f}"
    correct_mae = (Decimal(new) / len(rows)).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    claims = [
        (f"新版全样本 MAE 为 {printed_mae} 千克。", Decimal(printed_mae) == correct_mae),
        (f"新版全样本 WAPE 为 {sum(group) * 50:.2f}%。", round(sum(group) * 50, 2) == round(wape, 2)),
        (f"新版相对旧版的 MAE 降幅为 {(old - new) * 100 / total:.2f}%。",
         round((old - new) * 100 / total, 2) == round(pct, 2)),
        ("新版逐单绝对误差严格更小的单数超过总单数一半。", count > len(rows) / 2),
        ("所有行均可直接用于常规 MAPE，分母无需特殊处理。", False),
        ("不需额外假设，这批复验数据就能保证新工厂上线后误差也会降低。", False),
        (f"旧版按所有行合并计算的 WAPE 为 {old * 100 / total:.2f}%。", True),
    ]
    rng.shuffle(claims)
    (path / "草稿.md").write_text("\n".join(f"{i}. {line}" for i, (line, _) in enumerate(claims, 1)) + "\n", encoding="utf-8", newline="\n")
    prompt = """# 核查论文摘要
复验.csv 是仅有的记录，实测和两个版本的预测单位均为千克。逐条核对《草稿》，列出错误或证据不足的句号编号，在简报解释每个问题。数值声明按四舍五入到两位小数核对。MAE 是逐行绝对误差的均值，WAPE 是绝对误差和除以实测绝对值之和。给出新版 MAE、新版 WAPE、相对旧版的 MAE 降幅（后两项按百分数填，12% 写 12），以及新版严格改善的单数。
"""
    return prompt + HANDOFF + '{"reject":[按升序排列的编号],"mae":数字,"wape_pct":数字,"drop_pct":数字,"better":整数}', {
        "reject": [i for i, (_, valid) in enumerate(claims, 1) if not valid],
        "mae": new / len(rows), "wape_pct": wape, "drop_pct": pct, "better": count,
    }


def forecast(path, rng):
    features = ["记录号", "日期", "片区", "预报气温", "周末", "活动", "降雨"]
    train, future, truth, baseline = [], [], {}, {}
    ids = iter(rng.sample(range(10000, 100000), 126 * 3))
    for i in range(126):
        d = dt.date(2025, 3, 3) + dt.timedelta(days=i)
        temp = rng.randint(13, 31) + i // 30
        rain = int(rng.random() < 0.27)
        for k, zone in enumerate("XYZ"):
            event = int(rng.random() < 0.13)
            weekend = int(d.weekday() > 4)
            key = f"{zone}{next(ids)}"
            row = [key, d, zone, temp, weekend, event, rain]
            y = round(90 + k * 44 + (0.12 + k * .09) * i + 2 * (temp - 20)
                      + [32, -22, 9][k] * weekend + [55, 40, 60][k] * event
                      - (25 + 12 * weekend) * rain + rng.gauss(0, 9))
            if i < 112:
                train.append([*row, y])
            else:
                future.append(row)
                truth[key] = y
                baseline[key] = train[(105 + i % 7) * 3 + k][-1]
    rng.shuffle(train)
    rng.shuffle(future)
    table(path / "历史.csv", [*features, "订单量"], train)
    table(path / "未来.csv", features, future)
    prompt = """# 备货预测
根据三个片区的历史订单量及提前可得特征，为未来.csv 中接下来两周的每条记录预测订单量。一次性给出非负预测，可保留小数。方法自选。目标是全体未来记录 WAPE（绝对误差总和除以实际订单总量）尽可能小，至少优于各片区沿用最后一个已知星期同星期几订单量的方案。请在简报说明如何在历史期验证选择、潜在偏差以及备货建议。未来实际值尚未提供。
"""
    return prompt + HANDOFF + '{"pred":{"记录号":预测数值,...}}', {"truth": truth, "baseline": baseline}


def report(path, rng):
    # Shift the stratum mix between centres. Keep the within-stratum advantage small.
    rowdata = []
    first, second = rng.sample(["北站", "南站"], 2)
    for name, sizes in ((first, [241, 63]), (second, [63, 241])):
        for i, n in enumerate(sizes):
            success = round(n * ([.90, .55][i] + (name == second) * .055 + rng.uniform(-.012, .012)))
            rowdata.append([name, ["普通", "复杂"][i], n, success])
    rng.shuffle(rowdata)
    table(path / "工单.csv", ["服务点", "类型", "接单数", "按时数"], rowdata)
    rates = []
    for name in ("北站", "南站"):
        subset = [r for r in rowdata if r[0] == name]
        rates += [100 * sum(x[3] for x in subset) / sum(x[2] for x in subset),
                  50 * sum(x[3] / x[2] for x in subset)]
    prompt = """# 谁的服务更好
两个服务点争取同一笔绩效奖金。请依据附件给评审小组做一份中文短报告，用于会前快速讨论，无需写成长篇竞赛论文。比较两站原始按时率和两种工单类型各占 50% 时的标准化按时率，分析排名是否改变、解释原因，给出奖金建议及结论边界。四个百分比都要写在报告中，带百分号并保留两位小数。
请交付 paper_output/final_paper.docx 及其同名 PDF，2 至 8 页，含可编辑的 Word 数据表、对比图和至少一个可编辑的 Word 原生公式，保留计算依据供同事复核。仅用题内材料。
"""
    return prompt, {"rates": [f"{x:.2f}%" for x in rates]}


def generate(path: Path, case: str, round_no: int, changed=False):
    path.mkdir(parents=True, exist_ok=False)
    seed = 20261215 + 100 * CASES.index(case) + 10 * round_no + int(changed)
    make_task = (ledger, backtest, dispatch, audit, forecast, report)[CASES.index(case)]
    prompt, oracle = make_task(path, random.Random(seed))
    (path / "题面.md").write_bytes((prompt.strip() + "\n").encode())
    return oracle
