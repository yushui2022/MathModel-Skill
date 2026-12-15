"""Apply six fixed solutions to 100 new forecast datasets. Default mode only checks the saved data."""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

from capture import replay
from prepare import plan, sha
from score import answer_score, canonical
from summarize import HERE, NAMES, row
from tasks import ARMS, ROUNDS

INPUTS = range(100, 200)
EPS = 0.000001  # percentage points
SCRIPTS = {(t["round"], t["arm"]): t["id"] for t in plan() if t["case"] == "forecast"}
ARCHIVE = HERE / "results" / "forecast.jsonl"


def read_scripts():
    result = {}
    for key in SCRIPTS.values():
        path = HERE / "results" / (key + ".py.txt")
        record = json.loads((HERE / "results" / (key + ".json")).read_text(encoding="utf-8"))
        if path.is_symlink() or record["code_sha256"] != sha(path):
            raise ValueError(f"Submitted script differs from original {key}")
        result[key] = path.read_bytes()
    return result


def trial(r):
    return {"case": "forecast", "round": r}


def execute(file, wrapper):
    code = read_scripts()
    with file.open("x", encoding="utf-8", newline="\n") as handle:
        for r in INPUTS:
            results = {key: replay(src, trial(r), False, wrapper) for key, src in code.items()}
            record = {"round": r, "results": results}
            print(
                json.dumps(
                    record, sort_keys=True, ensure_ascii=False, allow_nan=False, separators=(",", ":")
                ),
                file=handle,
                flush=True,
            )
            print(r, [item["status"] for item in results.values()], flush=True)


def rescore(file):
    read_scripts()
    grades = {}
    for line in file.read_text(encoding="utf-8").splitlines():
        data = json.loads(line)
        r = data["round"]
        if r in grades or r not in INPUTS or set(data["results"]) != set(SCRIPTS.values()):
            raise ValueError(f"Wrong or incomplete forecast block {r}")
        grades[r] = {}
        for key, observed in data["results"].items():
            answer = observed.get("answer") if observed["status"] == "ok" else None
            grades[r][key] = answer_score(answer, trial(r))
    if set(grades) != set(INPUTS):
        raise ValueError("Missing forecast trials")
    return grades


def stats(grades):
    out = {}
    for (source_round, arm), key in SCRIPTS.items():
        control = SCRIPTS[source_round, "plain"]
        values = [g[key]["wape_pct"] for g in grades.values() if g[key]["wape_pct"] is not None]
        delta = [
            g[key]["wape_pct"] - g[control]["wape_pct"]
            for g in grades.values()
            if g[key]["wape_pct"] is not None and g[control]["wape_pct"] is not None
        ]
        out[key] = {
            "valid": len(values),
            "better_than_baseline": sum(g[key]["pass"] for g in grades.values()),
            "mean": statistics.mean(values) if values else None,
            "median": statistics.median(values) if values else None,
            "paired": len(delta),
            "lower": sum(d < -EPS for d in delta),
            "tie": sum(abs(d) <= EPS for d in delta),
            "higher": sum(d > EPS for d in delta),
            "mean_delta": statistics.mean(delta) if delta else None,
        }
    ref = next(iter(SCRIPTS.values()))
    return {
        "scripts": out,
        "baseline_mean": statistics.mean(g[ref]["baseline_pct"] for g in grades.values()),
    }


def render(grades, result):
    def fmt(x, unit="%"):
        return "—" if x is None else f"{x:.4f}{unit}"

    lines = [
        "# 原来领先的预测程序能一直领先吗",
        "",
        "这是看过主实验之后增加的程序稳定性检查。原始的 6 份预测脚本各读相同的 100 套新数据。"
        "每套有 42 条未知订单量。**没有再让模型生成代码。600 次执行只对应原来的 6 次作答。**",
        "",
        "见[执行前固定的程序、种子和统计规则]"
        "(https://github.com/yushui2022/MathModel-Skill/tree/228a6d2364ec13726b65e2c4a25561d7ddf3e16b/"
        "benchmarks/skill_ab/FORECAST_PROTOCOL.md)、[逐套预测](results/forecast.jsonl)与[评分程序](forecast_stability.py)。"
        "WAPE 越低越好。每套各占相同权重。上周同日方法的平均 WAPE 为 "
        + fmt(result["baseline_mean"])
        + "。比例保留四位小数，差值用未舍入的数值计算。",
        "",
        row("脚本来自", "条件", "源码", "有效输出", "优于上周同日", "均值", "中位数"),
        "|---|---|---|---:|---:|---:|---:|",
    ]
    for r in ROUNDS:
        for arm in ARMS:
            key = SCRIPTS[r, arm]
            x = result["scripts"][key]
            lines.append(
                row(
                    f"原题 {r}",
                    NAMES[arm],
                    f"[{key}](results/{key}.py.txt)",
                    f"{x['valid']}/100",
                    f"{x['better_than_baseline']}/100",
                    fmt(x["mean"]),
                    fmt(x["median"]),
                )
            )
    lines.extend(
        [
            "",
            "## 在同一套数据上相对无 Skill",
            "",
            "只配对来自同一原题的脚本。差值为安装组的 WAPE 减去无 Skill 组的 WAPE，负值表示误差更低。"
            "相差不超过 0.000001 个百分点算相同。均值与中位数只统计有效输出，未输出的配对单列。",
            "",
            row("脚本来自", "相比对象", "更低", "相同", "更高", "缺失", "平均差（百分点）"),
            "|---|---|---:|---:|---:|---:|---:|",
        ]
    )
    for r in ROUNDS:
        for arm in ARMS[1:]:
            x = result["scripts"][SCRIPTS[r, arm]]
            lines.append(
                row(
                    f"原题 {r}",
                    f"{NAMES[arm]} 相对无 Skill",
                    x["lower"],
                    x["tie"],
                    x["higher"],
                    len(INPUTS) - x["paired"],
                    fmt(x["mean_delta"], ""),
                )
            )
    lines.extend(
        [
            "",
            "每个版本只有两份模型写出的预测程序。100 套数据的生成机制相同，无法用表中任何一行估计重新向模型提问的胜率。"
            "同一份程序在不同订单上可以通过历史回测选择不同方法。未来的真实业务也可能与合成机制不同。",
            "",
            "## 如何复核",
            "",
            "下面的第一条命令只重读全部预测和隐藏真值，重算误差和本页。第二条命令会执行归档程序，"
            "请先逐一审阅并使用无网络、无凭据、可丢弃的隔离环境，安装[建模依赖](README.md#查看或重跑单份解答)。"
            "同主实验一样，可用 `--wrapper` 指定隔离执行器，输出使用新文件名。第三条命令核对自己的记录。"
            "浮点库略有差异时请对比误差，输出文件的字节也可能不同。",
            "",
            "```sh",
            "python benchmarks/skill_ab/forecast_stability.py",
            "python benchmarks/skill_ab/forecast_stability.py --execute-reviewed --save ../forecast-new.jsonl",
            "python benchmarks/skill_ab/forecast_stability.py --file ../forecast-new.jsonl",
            "```",
            "",
            "## 逐套 WAPE",
            "",
            "列名为主实验编号。前一组三列对应原题 1，后一组三列对应原题 2。组内依次为无 Skill、dev.4、dev.5。"
            "末列为沿用上周同日的结果。",
            "",
            row("数据", *(SCRIPTS[r, arm] for r in ROUNDS for arm in ARMS), "上周同日"),
            "|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for number in INPUTS:
        g = grades[number]
        lines.append(
            row(
                number,
                *(fmt(g[SCRIPTS[r, arm]]["wape_pct"]) for r in ROUNDS for arm in ARMS),
                fmt(g[SCRIPTS[1, "plain"]]["baseline_pct"]),
            )
        )
    return "\n".join(lines) + "\n"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument(
        "--execute-reviewed",
        action="store_true",
        help="Run reviewed scripts in an isolated environment. Requires --save.",
    )
    cli.add_argument("--save", type=Path, help="New .jsonl file for a fresh replay. No overwrite.")
    cli.add_argument("--wrapper", type=Path)
    cli.add_argument("--file", type=Path, default=ARCHIVE, help="Alternative saved data to score")
    cli.add_argument("--write", action="store_true", help="Regenerate FORECAST.md using the public record")
    args = cli.parse_args()
    if args.execute_reviewed:
        if not args.save or args.write or args.file != ARCHIVE:
            cli.error("Choose --save FILE and omit --file and --write while executing")
        execute(args.save, args.wrapper)
        args.file = args.save
    elif args.save or args.wrapper:
        cli.error("--save and --wrapper require --execute-reviewed")
    if args.write and args.file != ARCHIVE:
        cli.error("Can only update FORECAST.md from the public archive")
    grades = rescore(args.file)
    result = stats(grades)
    print(canonical(result))
    if args.file == ARCHIVE:
        page = HERE / "FORECAST.md"
        content = render(grades, result)
        if args.write:
            page.write_bytes(content.encode())
        elif page.read_text(encoding="utf-8") != content:
            raise SystemExit("Replayed WAPE table differs from stored results.")


if __name__ == "__main__":
    main()
