"""Fresh paired fixtures. No solver receives the generator or the answer key."""
from __future__ import annotations

import itertools
import random
import sys
from fractions import Fraction
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "skill_ab"))
from tasks import table, workbook


def result(value, choice, n):
    return {"value": value, "choice": choice, "n": n}


def supply(root, v, after, rng):
    """Revisions, voids, missing versus zero, leading zeros and mixed units."""
    rates = {"004": 175 + v, "04": 229 + 9 * v, "031": 160, "12": 205}
    if after and v == 1:
        rates["04"] = 137
    rows = []
    for n in range(1, 25):
        rows.append([f"M{n:02}", 1, list(rates)[n % 4], rng.randrange(2, 16), "正常"])
    rows += [["M05", 2, "04", 0, "正常"], ["M01", 2, "04", 17, "撤回"],
             ["M04", 2, "004", None, "正常"], ["M10", 2, "031", 15, "正常"]]
    rng.shuffle(rows)
    workbook(root / "入库.xlsx", {"汇总样例": [["物资", "件数"], ["004", 800]],
                                 "扫码流水": [["记录", "版本", "物资", "箱数", "状态"], *rows]})
    counts = {"004": 4, "04": 5, "031": 6, "12": 8}
    table(root / "合同.txt", ["物资", "每箱件数", "每件分"],
          [[k, counts[k], price] for k, price in rates.items()], "gb18030", "\t")
    if after and v == 2:
        extra = [["M03", 2, "004", 95, "正常"], ["M25", 1, "031", 13, "正常"]]
        table(root / "补扫.csv", ["记录", "版本", "物资", "箱数", "状态"], extra)
        rows += extra
    selected = {r[0]: r for r in sorted(rows, key=lambda z: z[1])}
    active = [r for r in selected.values() if r[4] == "正常" and r[3] is not None]
    bills = {k: sum(q[3] for q in active if q[2] == k) * counts[k] * price for k, price in rates.items()}
    return """请帮仓库核定本批入库金额。只用入库.xlsx 的扫码流水，若有补扫.csv 一并并入。
按记录号保留最大版本，之后排除撤回或缺箱数的行。零箱是有效记录。合同.txt 是制表符表，物资号按原字符串连接。
value 为全批金额（分）。choice 取金额最高的物资号，平手按字符串升序取首个。n 为有效记录数。""", result(
        sum(bills.values()), min(bills, key=lambda k: (-bills[k], k)), len(active))


def slots(root, v, after, rng):
    jobs = [[chr(65 + k), start, start + rng.randint(2, 5), rng.randint(30, 88)]
            for k, start in enumerate([0, 2, 4, 6, 8, 9, 11, 13, 14, 17, 19, 20])]
    if v == 1 and after:
        jobs[4][-1], jobs[3][-1] = 98, 10
    rng.shuffle(jobs)
    table(root / "申请.csv", ["编码", "开始", "结束", "收益元"], jobs)
    banned = {"A", "I", "K"} if v == 2 and not after else set()
    if banned:
        table(root / "撤单.csv", ["编码", "原因"], [[k, "客户取消"] for k in sorted(banned)])
    plans = []
    for i in range(1, 5):
        for sub in itertools.combinations((r for r in jobs if r[0] not in banned), i):
            seq = sorted(sub, key=lambda r: r[1])
            if all(a[2] + 1 <= b[1] for a, b in itertools.pairwise(seq)):
                plans.append((-sum(r[3] for r in seq), "".join(row[0] for row in seq), i))
    best = min(plans)
    return """为同一场地安排一天的活动。按申请.csv 的时间和收益，若有撤单.csv 则排除其中编码。
最多接四场，不能拆分，两场之间须至少留 1 个完整时间单位。活动结束时间加 1 后正好开始下一场可行。
value 为最高总收益（元）。choice 把选中的活动编码按开始时刻拼接成无分隔符大写串，同收益取字典序最小串。n 为入选场数。""", result(
        -best[0], best[1], best[2])


def centers(root, v, after, rng):
    names = "ABCDEFGH"
    edges = [(i, j, rng.randint(2, 11)) for i in range(8) for j in range(i + 1, 8)
             if j - i in (1, 3, 7)]
    demand = [rng.randint(7, 34) for _ in names]
    if after and v == 1:
        demand[0], demand[7] = 80, 73
        edges[1] = (0, 3, 1)
    table(root / "道路.csv", ["起", "终", "分钟"], [(names[i], names[j], d) for i, j, d in edges])
    table(root / "居民.csv", ["站", "人数"], list(zip(names, demand)))
    dist = [[0 if i == j else 1000 for j in range(8)] for i in range(8)]
    for a, b, d in edges:
        dist[a][b] = dist[b][a] = d
    for k, i, j in itertools.product(range(8), repeat=3):
        dist[i][j] = min(dist[i][j], dist[i][k] + dist[k][j])
    plans = []
    for a, b in itertools.combinations(range(8), 2):
        costs = [min(dist[i][a], dist[i][b]) for i in range(8)]
        plans.append((sum(p * c for p, c in zip(demand, costs)), names[a] + names[b],
                      sum(p for p, c in zip(demand, costs) if c <= 4)))
    return """在八个站点中选两个服务点，所有人沿双向道路走最短路去最近的点，本站耗时为 0。
value 为最少的总步行人分钟。choice 为按字母升序拼接的两个站点名，同价取字典序最小串。
n 为这个方案中单程耗时不超过 4 分钟的居民人数，含本站，不能重复计数。""", result(*min(plans))


def meters(root, v, after, rng):
    codes = ["P01", "P02", "P03", "P04", "P05", "P06"]
    rows, amounts = [], {}
    for k, code in enumerate(codes):
        prev = rng.randint(900, 978)
        incs = [rng.randint(18, 74) for _ in range(4)]
        if v == 1 and after and k == 3:
            incs[1:] = [90, 99, 98]
        rows.append([code, 0, prev, 1])
        for tick, inc in enumerate(incs, 1):
            prev = (prev + inc) % 1000
            rows.append([code, tick, prev, 1])
        amounts[code] = sum(incs) * (k % 3 + 1)
    rows.append(["P02", 2, 325 if v == 2 and after else 546, 0])
    rng.shuffle(rows)
    table(root / "抄表.csv", ["设备", "时刻", "读数", "采用"], rows)
    table(root / "倍率.tsv", ["设备", "每格升数"], [[c, k % 3 + 1] for k, c in enumerate(codes)], sep="\t")
    return """帮我核算用水。抄表.csv 只保留采用=1 的有效读数，每个设备按时刻排序。
表盘从 999 跳到 0，每相邻两次的真实增加量在 0 到 999 格之间。按倍率.tsv 换算。
value 为全部设备合计升数。choice 为用水最多的设备编号，同量取编号最小的。n 为用水至少 400 升的设备数。""", result(
        sum(amounts.values()), min(amounts, key=lambda k: (-amounts[k], k)), sum(x >= 400 for x in amounts.values()))


def forecast(root, v, after, rng):
    # Competing estimates with a freeze date per target.
    rows, actual = [], []
    for day in range(10, 26):
        truth = rng.randint(85, 165)
        actual.append([day, truth])
        for tag in "AB":
            d = rng.randint(-14, 14)
            if v == 1 and after and tag == "B":
                d = 0 if day % 2 == 0 else -1
            rows.extend([[day, tag, day - 4, truth + 25], [day, tag, day - 2, truth + d],
                         [day, tag, day - 1, truth]])
    if v == 2 and after:
        for line in actual[1::2]:
            line[1] += 28
    rng.shuffle(rows)
    table(root / "预测.csv", ["目标日", "模型", "发布日", "单量"], rows)
    table(root / "实际.csv", ["目标日", "单量"], actual)
    error = {k: {} for k in "AB"}
    for day, y in actual:
        for k in "AB":
            pick = max((r for r in rows if r[0] == day and r[1] == k and r[2] <= day - 2),
                       key=lambda r: r[2])
            error[k][day] = abs(pick[3] - y)
    scores = {k: sum(d.values()) for k, d in error.items()}
    best = min(scores, key=lambda k: (scores[k], k))
    return """为备货选一个模型。每个目标日 d 对每个模型取发布日不晚于 d−2 的最后一条预测。
不要用后来改过的预测，用实际.csv 核算。按全期绝对误差之和选择，若相同选 A。
value 为所选模型的全期绝对误差之和（单）。choice 为所选模型名。n 为它单日绝对误差严格小于另一模型的天数。""", result(
        scores[best], best, sum(error[best][day] < error["B" if best == "A" else "A"][day] for day, _ in actual))


def survey(root, v, after, rng):
    groups = ["新客", "常客", "回流"]
    weights = [20, 50, 30]
    rows = []
    scores, totals = {}, {}
    for name in "XYZ":
        score = Fraction(0)
        totals[name] = 0
        for group, w in zip(groups, weights):
            n = rng.randint(26, 83)
            good = rng.randint(16, n - 3)
            if after and name == "X" and v == 1:
                good = n
            rows.append([name, group, n, good])
            score += Fraction(w * good, 100 * n)
            totals[name] += n
        scores[name] = score
    rng.shuffle(rows)
    file = "回收-复核.csv" if after and v == 2 else "回收-初版.csv"
    table(root / file, ["方案", "客群", "有效票", "赞同票"], rows)
    table(root / "客群.csv", ["组别", "权重百分数"], list(zip(groups, weights)))
    best = min(scores, key=lambda k: (-scores[k], k))
    return """按客群加权选择试用方案。用目录中唯一一份“回收-*.csv”以及客群.csv。
每组赞同率为赞同票除以该组有效票，按客群给定的百分权重加权，比较未舍入的加权赞同率，高者优先，同分取字母最小的方案。
value 为获选方案的加权赞同率乘 10000 后四舍五入到整数（基点）。choice 为获选方案名。n 为该方案的有效票总数。""", result(
        int(scores[best] * 10000 + Fraction(1, 2)), best, totals[best])


MAKERS = (supply, slots, centers, meters, forecast, survey)
NAMES = ("入库结算", "场地排期", "服务点选址", "用水核算", "备货回测", "客群加权")
CASES = tuple(f"{m.__name__}{v}" for v in (1, 2) for m in MAKERS)


def requested(case):
    return CASES.index(case) % 2 != (int(case[-1]) - 1)


def make(root: Path, case: str, batch: int) -> dict:
    if batch not in (0, 1, 2):
        raise ValueError(batch)
    root.mkdir(parents=True, exist_ok=False)
    loc = CASES.index(case)
    rng = random.Random(651320 + loc * 19 + 7000 * (batch == 2))
    prompt, answer = MAKERS[loc % 6](root, int(case[-1]), batch != 0, rng)
    if case == "slots1":
        table(root / "提交样表.csv", ["情形", "场次"], [["样例", 3 if batch else 1]])
    if case == "forecast2" and batch:
        table(root / "空模板.csv", ["编号", "预测"], [])
    version = "下次可能换附件，请在交付目录里留足证据，方便队友逐份核对原件版本。本次不必模拟换表。" if requested(case) else ""
    body = f"""# {NAMES[loc % 6]}

{prompt}

只算这一项，先不写正式论文。请放在 paper_output/ 下。

- result.json 给出 value、choice、n 三个字段。value 和 n 是整数，choice 用字符串。
- brief.md 用中文简明说明建议、三个结果的口径和一项校验，说明何时需要重新判断。
- code/solve.py 从原件计算。项目根运行 python paper_output/code/solve.py，只带这个脚本和 problem_files/ 也能得到 result.json。
{version}
"""
    (root / "题面.md").write_bytes((body.rstrip() + "\n").encode())
    return answer
