"""Build a standalone, local comparison reader from the published data. Does not run submissions."""

from __future__ import annotations

import argparse
import base64
import json
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from forecast_stability import ARCHIVE, rescore, stats as forecast_stats
from guard_probe import stats as guard_stats
from prepare import sha
from score import score
from summarize import HERE, TITLES, load, summarize
from tasks import ARMS, CASES, ROUNDS, generate

sys.path.insert(0, str(HERE / "contest"))
from experiment import grade, references

BASE = "https://github.com/yushui2022/MathModel-Skill/blob"
TOPICS = {
    "ledger": "最新修订与货号排名",
    "dispatch": "全局最优分配",
    "backtest": "截止日与数据修订",
    "forecast": "未见数据的误差",
    "audit": "统计口径与证据边界",
    "report": "工单结构与排名反转",
}


def read(file):
    return json.loads(file.read_text(encoding="utf-8"))


def intro(case, w):
    if case == "ledger":
        return (
            f"标准答案为 {w['tickets']} 票、{w['kg']:,} 千克。每票平均到货重量最高的货号是 {w['top']}。"
        )
    if case == "dispatch":
        return (
            f"全局最低费用为正常时 {w['normal']['cost']:,} 元、B 仓停用后 {w['outage']['cost']:,} 元。"
            "两个情景都要给出可行的最优分配。"
        )
    if case == "audit":
        return (
            "需要修改第 "
            + "、".join(map(str, w["reject"]))
            + f" 句。新版平均绝对误差为 {w['mae']:.4f} 千克。"
        )
    if case == "backtest":
        return f"每个方案均核对 14 个预测值。A 与 B 的 MAE 分别为 {w['mae']['A']:.3f}、{w['mae']['B']:.3f} 人次。"
    if case == "forecast":
        return "按 3 个片区未来 14 天的 42 条订单量计算误差。原题和替换数据都以各自的上周同日预测为对照。"
    if case == "report":
        return "北站、南站各核对原始与标准化按时率，正确值依次为 " + "、".join(w["rates"]) + "。"
    raise ValueError(case)


def render_pages(pdf, doc, renderer):
    if sha(pdf) != doc["pdf_sha256"]:
        raise ValueError(f"PDF checksum mismatch at {pdf}")
    pages = [{"text": s} for s in doc["pdf_text"]]
    if renderer:
        with tempfile.TemporaryDirectory() as td:
            subprocess.run(
                [
                    renderer,
                    "-scale-to",
                    "1510",
                    "-jpeg",
                    "-jpegopt",
                    "quality=88,optimize=y",
                    str(pdf),
                    str(Path(td) / "p"),
                ],
                check=True,
                timeout=180,
            )
            images = sorted(Path(td).glob("p-*.jpg"), key=lambda file: int(file.stem.split("-")[1]))
            for page, image in zip(pages, images, strict=True):
                page["pic"] = base64.b64encode(image.read_bytes()).decode("ascii")
    return pages


def entry(record, pages, renderer):
    full = "trial" not in record
    folder = HERE / ("contest/results" if full else "results")
    tag = (record if full else record["trial"])["id"]
    item = {
        "id": tag,
        "inputs": record["inputs"],
        "t": record["elapsed_s"],
        "s": grade(record) if full else score(record),
    }
    if "documents" in record:
        doc = record["documents"]
        report = record["diagnostics"].get("format_report") or None
        item.update(
            excerpt=doc.get("word_text", "无原稿")[:1800],
            pages=len(doc.get("pdf_text", [])),
            report=report,
            audit=(report or {}).get("status"),
            **{k: doc.get(k, 0) for k in ("equations", "tables", "graphics")},
        )
        if "pdf_sha256" in doc:
            pages[tag] = render_pages(folder / "documents" / tag / "final_paper.pdf", doc, renderer)
        if full:
            item["schedule"] = record["schedule"]
    else:
        item.update(
            brief=record["brief"],
            code=(folder / (tag + ".py.txt")).read_text(encoding="utf-8")
            if record.get("code_sha256")
            else "",
            **{stage: record[stage].get("answer", record[stage]) for stage in ("original", "changed")},
        )
    return item


def dataset(ref, renderer):
    records = load(HERE / "results")
    summary = summarize(records)
    if summary != read(HERE / "summary.json"):
        raise ValueError("Rescore and inspect the archived observations before rendering")
    groups, pages = {}, {}
    with tempfile.TemporaryDirectory() as td:
        for case in CASES:
            sets = []
            for r in ROUNDS:
                source = Path(td) / f"{case}{r}"
                expected = generate(source, case, r)
                items = [entry(records[case, r, a], pages, renderer) for a in ARMS]
                prompt = (source / "题面.md").read_text(encoding="utf-8").strip()
                sets.append(
                    dict(label=f"第 {r} 套", prompt=prompt, intro=intro(case, expected), items=items)
                )
            groups[case] = {
                "name": TITLES[case],
                "title": TITLES[case] + " · " + TOPICS[case],
                "sets": sets,
            }
    full = {}
    for file in sorted((HERE / "contest/results").glob("*.json")):
        record = read(file)
        full[record["arm"]] = entry(record, pages, renderer)
    money = "、".join(f"{amount / 100:,.2f}" for amount in references())
    groups["contest"] = {
        "name": "完整论文（补充）",
        "title": "校园光储调度 · 独立案例",
        "sets": [
            {
                "label": "补充题",
                "items": [full[a] for a in ARMS],
                "prompt": (HERE / "contest/problem/赛题.md").read_text(encoding="utf-8").strip(),
                "intro": f"每组一次，独立于主实验。三问核心金额依次为 {money} 元。"
                "验收逐时调度表的可行性与最优性，页数含附录。",
            }
        ],
    }
    return dict(
        base=f"{BASE}/{ref}/benchmarks/skill_ab",
        stats=summary["by_arm"],
        groups=groups,
        pages=pages,
        stability=forecast_stats(rescore(ARCHIVE)),
        guard=guard_stats(read(HERE / "guard.json")),
        takeaway="本轮强模型在无 Skill 条件下也能独立计算和复算。安装组更常保留附件校验值，交付耗时也更长。"
        "是否值得使用，取决于任务要交接哪些证据。",
    )


def revision():
    try:
        return subprocess.check_output(
            ["git", "rev-parse", "HEAD"], cwd=HERE, text=True, stderr=subprocess.DEVNULL
        ).strip()
    except (FileNotFoundError, subprocess.CalledProcessError):
        return "standard"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path, help="A new HTML file outside the repository")
    cli.add_argument(
        "--ref", default=revision(), help="GitHub revision for links (default HEAD or standard)"
    )
    cli.add_argument("--text-only", action="store_true", help="Use page text. No Poppler required.")
    args = cli.parse_args()
    if not re.fullmatch(r"[a-zA-Z0-9/_-][a-zA-Z0-9/_.-]*", args.ref) or ".." in args.ref:
        cli.error("Invalid GitHub revision")
    if args.output.suffix.lower() != ".html" or args.output.exists():
        cli.error("Choose a new .html file")
    renderer = None if args.text_only else shutil.which("pdftoppm")
    if not renderer:
        print("Text-only reader. Install Poppler for page images.")
    data = dataset(args.ref, renderer)
    # Escape '<' to prevent any submitted text from ending the JSON script element.
    raw = json.dumps(data, ensure_ascii=False, allow_nan=False, separators=(",", ":")).replace(
        "<", "\\u003c"
    )
    template = (HERE / "report_template.html").read_text(encoding="utf-8")
    if template.count("__BENCHMARK_DATA__") != 1:
        raise ValueError("Expected a single data slot")
    with args.output.open("x", encoding="utf-8") as out:
        out.write(template.replace("__BENCHMARK_DATA__", raw))
    print(
        args.output.name,
        len(data["groups"]),
        "task types,",
        sum(map(len, data["pages"].values())),
        "pages",
    )


if __name__ == "__main__":
    main()
