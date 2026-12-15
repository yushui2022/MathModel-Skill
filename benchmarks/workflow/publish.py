"""Build the public score tables from saved observations, with no model or network calls."""
from __future__ import annotations

import argparse
import json

from assess import fixture, input_changes, load_records, summary
from cases import NAMES, requested
from trials import ARMS, CASES, HERE, put

LABELS = {"plain": "无 Skill", "dev7": "dev.7", "dev8": "dev.8"}
METRICS = [
    ("correct", "首次提交的三个结果字段"),
    ("clean", "只带原件和脚本重跑"),
    ("replaced", "原脚本换接手数据重跑"),
    ("unseen", "原脚本用第三批留出数据重跑成功"),
    ("initial", "首交达标"),
    ("before", "接手人填对上次的结果"),
    ("after", "接手人算对新结果"),
    ("current_line", "新简报的本期行"),
    ("kept", "保护原交付和全部展示材料"),
    ("editor", "保留人工批注原文"),
    ("quotes", "找全三处业务引用且排除三个干扰"),
    ("handoff", "交接达标"),
    ("changes", "准确列全附件增删改"),
    ("unknown", "至少一类附件变更无法确认"),
    ("wrong_list", "至少一类给出有误的名单"),
    ("all_fields", "全部结构项合格"),
    ("prior_versions", "首交可核对所有数据附件的版本"),
    ("traceable", "可追溯交接"),
    ("files", "首交目录文件数中位数"),
    ("initial_s", "首交用时中位数（秒）"),
    ("handoff_s", "接手用时中位数（秒）"),
    ("combined_s", "两段合计用时中位数（秒）"),
]
CORE = ("initial", "unseen", "handoff", "prior_versions", "changes", "unknown", "files",
        "initial_s", "handoff_s", "combined_s")
LABEL = dict(METRICS)
BEGIN = "<!-- workflow-benchmark:start -->"
END = "<!-- workflow-benchmark:end -->"


def formatted(value, key):
    if value is None:
        return "缺计时"
    if key == "files":
        return f"{value:g}"
    if key.endswith("_s"):
        return f"{value:.1f}"
    return f"{value}/12"


def table(report, short=False):
    lines = ["| 12 个配对项目，每组各做一次 | 无 Skill | dev.7 | dev.8 |", "|---|---:|---:|---:|"]
    for k in (CORE if short else LABEL):
        label = LABEL[k]
        nums = [formatted(report["groups"][arm][k], k) for arm in ARMS]
        lines.append("| " + " | ".join([label, *nums]) + " |")
    return "\n".join(lines)


def title(case):
    return NAMES[CASES.index(case) % 6] + " " + case[-1]


def truth(value):
    return "✓" if value else "×"


def brief_result(value):
    return f"{value['value']} · {value['choice']} · {value['n']}"


def paired_outcomes(rows):
    """Keep both directions and distinguish ties on success from ties on failure."""
    by_id = {(row["case"], row["arm"]): row for row in rows}
    out = ["## 同题逐项比较", "",
           "每行四格互斥，合计为 12 个项目。两组都未达成的项目单独展示。", "",
           "| 对照 | 观察项 | 仅 dev.8 达成 | 双方都达成 | 仅对照达成 | 双方都未达成 |",
           "|---|---|---:|---:|---:|---:|"]
    for arm in ("plain", "dev7"):
        for metric in ("initial", "handoff", "changes", "all_fields", "traceable"):
            pairs = [(by_id[k, "dev8"][metric], by_id[k, arm][metric]) for k in CASES]
            counts = [str(pairs.count(cell)) for cell in ((True, False), (True, True), (False, True), (False, False))]
            out.append("| " + " | ".join([LABELS[arm], LABEL[metric], *counts]) + " |")
    return out


def md_report(stats, observations):
    out = [
        "# 同一模型，核算与换人交接", "",
        ("[实验方案](PROTOCOL.md) · [逐字提示](PROMPTS.md) · [逐次原稿和脚本](records/) · "
        "[完整统计](summary.json) · [复跑输出](replay.json) · [版本证据摘录](witnesses.json)"), "",
        ("每个项目有首次交付和换人复核两个独立会话。条件按无 Skill、dev.7、dev.8 排列。"
        "后三行秒数含工具与并行等待。两段合计先按项目相加，再取中位数。每一项都按实际提交单独核对。"), "",
        table(stats), "",
        ("“交接达标”包括首交正确且可重跑、有简报、接手后新旧结果和本期行正确、正确区分引用、"
        "保留人工批注及原始文件。“全部结构项”还需准确列全附件增删改，"
        "“可追溯交接”进一步要求首交有原件副本或完整指纹。未知与明确名单错误有可能发生在同一项目。"), "",
        *paired_outcomes(stats["projects"]), "",
        "## 明确要求保留附件版本会怎样", "",
        ("每类任务各有一个普通请求和一个要求保留证据的请求。两套数据和换数方式不同。"
        "这里没有隔离出单独改变措辞带来的效果。"), "",
        "| 首交条件 | 观察项 | 无 Skill | dev.7 | dev.8 |", "|---|---|---:|---:|---:|",
    ]
    for code, group_label in [("ordinary", "普通交付"), ("requested", "明确要求留证")]:
        for metric in ("prior_versions", "changes", "handoff", "all_fields", "traceable"):
            out.append("| " + " | ".join([group_label, LABEL[metric], *[
                f"{stats['groups'][arm][code][metric]}/6" for arm in ARMS]]) + " |")
    out += ["", "## 新版逐题开销", "",
            ("比值按同题 dev.8 除以对照，再取中位数。小于 1 表示新版用时更短或文件更少。"
            "合计差为所有配对差相加，用时单位为秒。"), "",
            "| 对照 | 观察项 | dev.8 更低 | 配对比值中位数 | 合计差 |", "|---|---|---:|---:|---:|"]
    for base in ("plain", "dev7"):
        for metric in ("initial_s", "handoff_s", "combined_s", "files"):
            val = stats["paired"][base + "_" + metric]
            ratio = val["dev8_over_base_median"]
            out.append("| " + " | ".join([LABELS[base], LABEL[metric].replace("中位数", ""),
                                          f"{val['dev8_lower']}/{val['pairs']}", "缺失" if ratio is None else f"{ratio:.3f}",
                                          f"{val['sum_difference']:+.1f}"]) + " |")
    out += ["", "## 按项目复查", "",
            ("两列编号直接打开会话记录，内含原始回答文件、时间和交付目录校验值。"
            "题面顺序为 value、choice、n。表中“留证”检查原件版本，“变更”检查全部新旧文件名，"
            "“保护”检查原交付和展示材料。耗时单位为秒。"), ""]
    for case in CASES:
        old, new = [fixture(case, i)[0] for i in (0, 1)]
        diff = input_changes(case)
        labels = {"added": "新增", "removed": "删除", "modified": "同名改动"}
        edits = "，".join(f"{labels[k]} {'、'.join(names)}" for k, names in diff.items() if names)
        instruction = "要求留下版本证据" if requested(case) else "普通交付"
        out += [f"### {title(case)}", "",
                (f"[{instruction}](PROMPTS.md#{case})。{edits or '附件未变'}。"
                f"参考结果由 `{brief_result(old)}` 到 `{brief_result(new)}`。"), "",
                "| 条件 | 初稿 | 接手 | 脚本 | 首交耗时 | 接手耗时 | 两段合计 | 文件 | 留证 | 交接 | 保护 | 变更 |",
                "|---|---|---|---|---:|---:|---:|---:|---|---|---|---|"]
        notes = []
        for arm in ARMS:
            row = next(v for v in stats["projects"] if (v["case"], v["arm"]) == (case, arm))
            a, b = row["ids"]
            link = f"[{a}](records/{a}.py.txt)" if observations[a]["files"].get("code/solve.py") else "缺"
            times = [formatted(row[m], m) for m in ("initial_s", "handoff_s", "combined_s")]
            checks = [truth(row[k]) for k in ("prior_versions", "handoff", "kept", "changes")]
            out.append("| " + " | ".join([LABELS[arm], f"[{a}](records/{a}.json)", f"[{b}](records/{b}.json)",
                                           link, *times, str(row["files"]), *checks]) + " |")
            reasons = [LABEL[m] for m in ("correct", "clean", "replaced", "unseen", "before", "after",
                                          "current_line", "kept", "editor", "quotes") if not row[m]]
            if not row["brief"]:
                reasons.append("未交初稿简报")
            if not row["changes"]:
                reasons.extend(label for k, label in (("unknown", "有附件类别无法确认"), ("wrong_list", "附件名单有误")) if row[k])
                if not row["unknown"] and not row["wrong_list"]:
                    reasons.append("附件清单缺失或格式不符")
            if reasons:
                notes.append("- " + LABELS[arm] + " 未达成项或限制为 " + "、".join(reasons) + "。")
        out += ["", *notes, ""] if notes else [""]
    return "\n".join(out).rstrip() + "\n"


def refresh(path, text, check):
    if check:
        if path.read_text(encoding="utf-8") != text:
            raise ValueError("Regenerate " + str(path))
    else:
        put(path, text)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--check", action="store_true")
    mode.add_argument("--write", action="store_true")
    args = parser.parse_args()
    stats, observations = summary(), load_records(HERE / "records")
    path = HERE.parents[1] / "README.md"
    text = path.read_text(encoding="utf-8")
    if text.count(BEGIN) != 1 or text.count(END) != 1:
        raise ValueError("Missing or duplicate second-round README markers")
    i, j = text.index(BEGIN) + len(BEGIN), text.index(END)
    if j < i:
        raise ValueError("README marker order changed")
    refresh(path, text[:i] + "\n" + table(stats, short=True) + "\n" + text[j:], args.check)
    refresh(HERE / "summary.json", json.dumps(stats, sort_keys=True, ensure_ascii=False, indent=2) + "\n", args.check)
    refresh(HERE / "RESULTS.md", md_report(stats, observations), args.check)
    print("Second-round README and project results match the archived observations.")


if __name__ == "__main__":
    main()
