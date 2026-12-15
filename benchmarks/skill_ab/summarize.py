"""Verify inputs, rescore archived JSON without executing solutions, and render tables."""
from __future__ import annotations

import argparse
import json
import statistics
import tempfile
from pathlib import Path

from capture import parse_answer
from guard_probe import stats as guard_stats
from prepare import fingerprints, plan, sha
from score import canonical, expected, matches, score
from tasks import ARMS, CASES, ROUNDS, generate

HERE = Path(__file__).resolve().parent
TITLES = dict(zip(CASES, ("多表对账", "滚动回测", "停仓调度", "摘要纠错", "订单预测", "评审短报告")))
NAMES = dict(zip(ARMS, ("无 Skill", "dev.4", "dev.5")))


def load(folder):
    trials = list(plan())
    records = {}
    names = {spec["id"] + ".json" for spec in trials}
    if names != {p.name for p in folder.glob("*.json")}:
        raise ValueError("Missing or extra trial JSON. Do not drop failed trials.")
    with tempfile.TemporaryDirectory() as tmp:
        for t in trials:
            key = t["id"]
            record = json.loads((folder / f"{key}.json").read_text(encoding="utf-8"))
            if record["trial"] != t:
                raise ValueError(f"Trial label mismatch {key}")
            src = Path(tmp) / (t["case"] + str(t["round"]))
            if not src.exists():
                generate(src, t["case"], t["round"])
            if record["inputs"] != fingerprints(src):
                raise ValueError(f"Input hashes differ in trial {key}")
            if not set(record["observed_hashes"]) <= set(record["inputs"].values()):
                raise ValueError(f"Unknown hash in trial {key}")
            if record.get("original", {}).get("status") == "ok":
                original = folder / "original" / f"{key}.json"
                if parse_answer(original) != record["original"]:
                    raise ValueError(f"Original answer differs in trial {key}")
            script = folder / f"{key}.py.txt"
            digest = sha(script) if script.is_file() else None
            if digest != record.get("code_sha256"):
                raise ValueError(f"Script hash mismatch {key}")
            if "clean" in record and not digest and record["clean"]["status"] != "missing_script":
                raise ValueError(f"Missing archived script for trial {key}")
            records[t["case"], t["round"], t["arm"]] = record
    return records


def median(rows):
    values = [x["elapsed_s"] for x in rows if x["elapsed_s"] is not None]
    return statistics.median(values) if values else None


def compare(rows):
    """Count paired wins/ties/losses vs plain for a binary criterion."""
    return {arm: {"win": sum(r[arm] and not r["plain"] for r in rows),
                  "tie": sum(r[arm] == r["plain"] for r in rows),
                  "loss": sum(not r[arm] and r["plain"] for r in rows)}
            for arm in ARMS if arm != "plain"}


def summarize(records):
    scored = {key: score(rec) for key, rec in records.items()}
    summary = {}
    for arm in ARMS:
        all_rows = [v for (c, r, a), v in records.items() if a == arm]
        analytics = [row for row in all_rows if row["trial"]["case"] != "report"]
        docs = [row for row in all_rows if row["trial"]["case"] == "report"]
        scores = [v for (c, r, a), v in scored.items() if a == arm]
        analysis = [v for v in scores if "original" in v]
        summary[arm] = {
            "exact": sum(s["original"]["pass"] for s in analysis if "wape_pct" not in s["original"]),
            "forecast": sum(s["original"]["pass"] for s in analysis if "wape_pct" in s["original"]),
            **{stage: sum(s[stage]["pass"] for s in analysis) for stage in ("original", "clean", "changed")},
            "same_answer": sum(s["same_answer"] for s in analysis),
            "handoff": sum(s["handoff"] for s in analysis),
            "report": sum(s["report"]["pass"] for s in scores if "report" in s),
            "trace": sum(s["trace"] for s in scores),
            "preflight_files": sum(r["preflight_files"] for r in all_rows),
            "analysis_median_s": median(analytics), "report_median_s": median(docs),
            "timings": sum(r["elapsed_s"] is not None for r in all_rows),
        }
    # Additional description of cost. Do not combine inputs, output files
    # or time into any of the pre-specified success metrics.
    pair_times = {}
    for arm in ARMS:
        deltas, ratios, counts = [], [], []
        for case in CASES:
            if case == "report":
                continue
            for r in ROUNDS:
                rec = records[case, r, arm]
                t = rec["elapsed_s"]
                ref = records[case, r, "plain"]["elapsed_s"]
                counts.append(rec["diagnostics"]["output_files"])
                if ref and t is not None:
                    deltas.append(t - ref)
                    ratios.append(t / ref)
        pair_times[arm] = {
            "pairs": len(deltas), "longer": sum(t > 0 for t in deltas),
            "median_delta_s": statistics.median(deltas) if deltas else None,
            "median_ratio": statistics.median(ratios) if ratios else None,
            "median_files": statistics.median(counts),
        }
    pairs = {}
    for criterion in ("original", "clean", "changed", "handoff", "report", "trace"):
        blocks = []
        for c in CASES:
            for r in ROUNDS:
                if criterion not in scored[c, r, "plain"]:
                    continue
                values = {a: scored[c, r, a][criterion] for a in ARMS}
                blocks.append({a: x["pass"] if isinstance(x, dict) else x for a, x in values.items()})
        pairs[criterion] = compare(blocks)
    by_id = {records[k]["trial"]["id"]: {"scores": s, "elapsed_s": records[k]["elapsed_s"]}
             for k, s in scored.items()}
    errata = {}
    for arm in ARMS:
        key = ("audit", 1, arm)
        rec = records[key]
        before = {**expected("audit", 1, True), "reject": [1, 3, 5, 6]}
        old = rec["changed"]["status"] == "ok" and matches(rec["changed"].get("answer"), before)
        new = scored[key]["changed"]["pass"]
        errata[arm] = {"before": old, "after": new,
                       "total_before": summary[arm]["changed"] + int(old) - int(new),
                       "total_after": summary[arm]["changed"]}
    return {"by_arm": summary, "paired_vs_plain": pairs, "trials": by_id, "rounding_erratum": errata,
            "analysis_cost_exploratory": pair_times}


def row(*values):
    return "| " + " | ".join(map(str, values)) + " |"


def flag(x):
    return "✓" if x else "×"


def secs(t):
    return "缺失" if t is None else f"{t:.1f}"


def pct(x):
    return "缺失" if x is None else f"{x:.3f}%"


def render(records, result, folder):
    stats, trials = result["by_arm"], result["trials"]
    lines = [
        "# 逐例复算",
        "",
        "本页由 [summarize.py](summarize.py) 生成，原始记录和脚本见 [results](results/)。"
        "每一行的三组输入字节相同。✓ 表示这一项达标，× 表示未达标。未收到某项交付时按未达标处理。",
        "",
        "## 主要结果",
        "",
        row("指标", *NAMES.values()),
        "|---|---:|---:|---:|",
    ]
    labels = {"exact": ("封闭题全部字段正确", 8), "forecast": ("开放预测优于上周同日", 2),
              "original": ("分析原题达标（以上合计）", 10), "clean": ("仅脚本与原件重跑达标", 10),
              "same_answer": ("原答与重跑内容一致", 10), "changed": ("替换附件后达标", 10),
              "handoff": ("完整交接（含非空简报）", 10), "report": ("短报告客观项全部通过", 2),
              "trace": ("附加观察 · 所有附件哈希可查", 12),
              "preflight_files": ("预检和清单文件均存在（不计分）", 12), "timings": ("有效计时", 12)}
    for key, (title, n) in labels.items():
        lines.append(row(title, *(f"{stats[a][key]}/{n}" for a in ARMS)))
    for key, title in (("analysis_median_s", "分析耗时中位数（秒）"), ("report_median_s", "短报告耗时中位数（秒）")):
        lines.append(row(title, *(secs(stats[a][key]) for a in ARMS)))
    lines += ["", "## 与无 Skill 配对", "",
              "按同题同附件比较二值指标。依次为安装组独自通过、两边同结果、无 Skill 组独自通过的组数。两边都未通过也算同结果。", "",
              row("指标", "dev.4 胜 / 平 / 负", "dev.5 胜 / 平 / 负"), "|---|---:|---:|"]
    for key, groups in result["paired_vs_plain"].items():
        lines.append(row(labels[key][0], *(" / ".join(str(x[k]) for k in ("win", "tie", "loss"))
                                          for x in groups.values())))
    lines += ["", "## 同题耗时与文件数量", "",
              "补充描述，仅含 10 道分析题。先将每一对的用时相减、相除，再取中位数。"
              "文件数按交付时 `paper_output/` 下的所有普通文件计，排除符号链接、Python 字节码缓存和 `.DS_Store`。"
              "它包括中间记录和图表，无法用来推断 token、价格或用户真正读了几份文件。", "",
              row("条件", "慢于无 Skill 的对数", "耗时差中位数（秒）", "耗时比中位数", "交付目录文件数中位数"),
              "|---|---:|---:|---:|---:|"]
    for a, x in result["analysis_cost_exploratory"].items():
        ratio = "缺失" if x["median_ratio"] is None else f"{x['median_ratio']:.2f} 倍"
        if a == "plain":
            lines.append(row(NAMES[a], "—", "—", "—", f"{x['median_files']:g}"))
        else:
            lines.append(row(NAMES[a], f"{x['longer']}/{x['pairs']}", secs(x["median_delta_s"]),
                             ratio, f"{x['median_files']:g}"))
    lines += ["", "## 逐题记录", "",
              "点击编号查看该次原始记录。分析题的三项依次为原交付、干净重跑、替换附件。报告题只计一次文档检查。末列的哈希仅用于观察可追溯性。", "",
              row("题目", "条件", "记录", "交付物", "达标", "墙钟秒", "附件哈希"), "|---|---|---|---|:---:|---:|:---:|"]
    for c in CASES:
        for r in ROUNDS:
            for a in ARMS:
                rec = records[c, r, a]
                num = rec["trial"]["id"]
                s = trials[num]["scores"]
                checks = ["report"] if c == "report" else ["original", "clean", "changed"]
                script = f"[源码](results/{num}.py.txt)" if "code_sha256" in rec else "—"
                if c == "report":
                    doc_path = f"results/documents/{num}/final_paper"
                    script = " · ".join(f"[{ext.upper()}]({doc_path}.{ext})" for ext in ("docx", "pdf")
                                        if (folder / f"{doc_path}.{ext}").is_file()) or "—"
                lines.append(row(TITLES[c] + f" {r}", NAMES[a], f"[{num}](results/{num}.json)", script,
                                 " ".join(flag(s[k]["pass"]) for k in checks), secs(rec["elapsed_s"]),
                                 flag(s["trace"])))
    lines += ["", "## 未来订单误差", "",
              "全体 42 条记录的 WAPE，越低越好。每位求解者只看过原题训练集和未来特征。换数使用其交付脚本重新拟合。", "",
              row("数据", "上周同日", *NAMES.values()), "|---|---:|---:|---:|---:|"]
    for r in ROUNDS:
        for stage, label in (("original", "原题"), ("changed", "换数")):
            values = [trials[records["forecast", r, arm]["trial"]["id"]]["scores"][stage] for arm in ARMS]
            lines.append(row(f"第 {r} 套 · {label}", pct(values[0]["baseline_pct"]), *(pct(v["wape_pct"]) for v in values)))
    lines += ["", "## 纠错题舍入勘误", "",
              "第 1 套替换数据的 MAE 为 7.125 千克。根据题面四舍五入到两位应为 7.13。"
              "初版答案误把草稿中的 7.12 判为正确。下表按同一批实际输出重算，详见[勘误记录](ERRATA.md)。", "",
              row("条件", "该例原判", "该例更正", "总换数达标原判", "总换数达标更正"), "|---|---:|---:|---:|---:|"]
    for a, e in result["rounding_erratum"].items():
        lines.append(row(NAMES[a], flag(e["before"]), flag(e["after"]),
                         f"{e['total_before']}/10", f"{e['total_after']}/10"))
    lines += ["", "## 成品逐项核对", "",
              "比率顺序为北站原始、北站标准化、南站原始、南站标准化。只检查四个正确百分数在两份文档中均可提取，未判断其在文中的对应关系。", ""]
    for r in ROUNDS:
        lines += [f"第 {r} 套应见 " + "、".join(expected("report", r)["rates"]) + "。", "",
                  row("条件", "Word 数值", "表格", "图形", "原生公式", "PDF 页数", "PDF 数值"), "|---|---:|---:|---:|---:|---:|---:|"]
        for a in ARMS:
            rec = records["report", r, a]
            v = trials[rec["trial"]["id"]]["scores"]["report"]["checks"]
            lines.append(row(NAMES[a], *(flag(v[k]) for k in ("word_rates", "table", "chart", "equation")),
                             str(len(rec["documents"].get("pdf_text", []))) + " " + flag(v["pages"]), flag(v["pdf_rates"])))
        lines.append("")
    lines += ["## 短报告的内部检查", "",
              "这部分为事后诊断，不参与成品得分。S7 核对写作、证据和修订，S8 同时包含文稿结构与渲染。"
              "渲染通过与 S8 通过是两个不同结果。点击编号可在 `diagnostics.format_report` 中查看留存的原因。"
              "空项表示交付目录中没有该记录，无 Skill 组没有这套检查。", "",
              row("编号", "条件", "声明范围", "S7", "PDF 渲染", "S8", "失败项数"),
              "|---|---|---|---|---|---|---:|"]
    for r in ROUNDS:
        for a in ARMS:
            rec = records["report", r, a]
            num = rec["trial"]["id"]
            diag = rec["diagnostics"]
            fmt = diag["format_report"]
            lines.append(row(f"[{num}](results/{num}.json)", NAMES[a], fmt.get("delivery_mode") or "—",
                             diag.get("draft_status") or "—", fmt.get("render_status") or "—",
                             fmt.get("status") or "—", len(fmt["failures"]) if fmt else "—"))
    return "\n".join(lines) + "\n"


def homepage(result, records):
    stats = result["by_arm"]
    def counts(label, denominator):
        return [f"{stats[a][label]}/{denominator}" for a in ARMS]

    forecasts = []
    for a in ARMS:
        cells = []
        for r in ROUNDS:
            key = records["forecast", r, a]["trial"]["id"]
            cells.append(pct(result["trials"][key]["scores"]["original"]["wape_pct"]))
        forecasts.append(" / ".join(cells))
    data = json.loads((HERE / "guard.json").read_text(encoding="utf-8"))
    g = guard_stats(data)
    for arm in ("dev4", "dev5"):
        ids = sorted((x["case"], x["round"]) for x in data[arm])
        if ids != sorted((c, r) for c in CASES for r in ROUNDS):
            raise ValueError("Missing, duplicate or extra diagnostic observations")
    return "\n".join([
        row("同一批输入", "无 Skill", "Standard dev.4", "Standard dev.5"),
        "|---|---:|---:|---:|",
        row("封闭题全部字段正确", *counts("exact", 8)),
        row("未来订单 WAPE（两套，越低越好）", *forecasts),
        row("仅交付脚本和原始附件重跑达标", *counts("clean", 10)),
        row("换成未见过的同结构数据后达标", *counts("changed", 10)),
        row("Word 与 PDF 的指定客观项全部通过", *counts("report", 2)),
        row("附加观察 · 可查到每份附件的 SHA-256", *counts("trace", 12)),
        row("10 次分析的耗时中位数", *(secs(stats[a]["analysis_median_s"]) + " 秒" for a in ARMS)),
        row("2 次短报告的耗时中位数", *(secs(stats[a]["report_median_s"]) + " 秒" for a in ARMS)),
        "",
        "**另测项目续做。** 预检完成后再改一个数字、删除原表或补交新表，"
        "分别单独运行输入检查。下表只测[固定安装包的行为](benchmarks/skill_ab/GUARD.md)，没有调用模型。",
        "",
        row("12 套材料", "dev.4", "dev.5"), "|---|---:|---:|",
        *(row(title, *(f"{g[arm][key]}/12" for arm in ("dev4", "dev5"))) for key, title in (
            ("original", "原件未变时正常通过"), ("modified", "同名同大小改值后报警"),
            ("missing", "删除附件后报警"), ("added", "新增附件后报警"))),
    ])


def check_homepage(path, table, write):
    start, end = "<!-- skill-ab:start -->", "<!-- skill-ab:end -->"
    text = path.read_text(encoding="utf-8")
    if text.count(start) != 1 or text.count(end) != 1 or text.index(start) >= text.index(end):
        raise ValueError("Missing or ambiguous benchmark table markers")
    before = text.split(start)[0]
    after = text.split(end)[1]
    rendered = f"{before}{start}\n{table}\n{end}{after}"
    if write:
        path.write_bytes(rendered.encode())
    elif text != rendered:
        raise SystemExit("README.md metrics do not match archived observations.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--write", action="store_true", help="Regenerate derived files")
    parser.add_argument("--directory", type=Path, default=HERE, help="Directory containing results/")
    parser.add_argument("--readme", type=Path, help="Also verify or refresh the marked homepage table")
    args = parser.parse_args()
    root = args.directory
    records = load(root / "results")
    result = summarize(records)
    for label, content in [("summary.json", canonical(result)), ("RESULTS.md", render(records, result, root))]:
        dest = root / label
        if args.write:
            dest.write_bytes(content.encode("utf-8"))
        elif dest.read_text(encoding="utf-8") != content:
            raise SystemExit(f"Mismatch in {label}. Inspect inputs before regenerating.")
    if args.readme:
        check_homepage(args.readme, homepage(result, records), args.write)
    print("Verified 36 observations in 12 matched blocks. No agent or solver was run.")
    print(canonical(result["by_arm"]), end="")


if __name__ == "__main__":
    main()
