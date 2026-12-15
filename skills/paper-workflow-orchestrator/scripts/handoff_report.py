"""Local, read-only inventory and change suggestions for a team handoff."""
from __future__ import annotations

import json
import math
import os
import re
from decimal import Decimal
from pathlib import Path

from installation import inside, load, no_links, sha256

OUT = "paper_output/"
META = OUT + "handoff/"
METRICS = OUT + "results/metrics.json"
PLAN = OUT + "plan/data_plan.json"
CLEANING = OUT + "data_cleaned/cleaning_report.json"
DOC = {".md", ".txt", ".docx", ".pdf", ".tex"}
IMAGE = {".png", ".jpg", ".jpeg", ".svg", ".eps", ".webp"}
TABLE = {".csv", ".xlsx", ".xls", ".tsv"}
LABEL = {"code": "计算入口", "result": "结果", "doc": "简报或文稿", "figure": "图", "table": "表",
         "source": "来源计划", "claims": "数值引用"}
NUMBER = r"(?<![\d.])[-+]?(?:\d{1,3}(?:,\d{3})+|\d+)(?:\.\d+)?(?:[eE][-+]?\d+)?(?!\d|\.\d)"
BOUND = re.compile(r"(" + NUMBER + r")(<!--mm:(/[^<>\n]+)-->)")


def files(root: Path, folder: str):
    """Do not follow directory links, reparse points or non-regular files."""
    start = inside(root, folder)
    if not start.exists():
        return
    if not start.is_dir():
        raise ValueError(f"目录无效 {folder}")

    def fail(exc):
        raise exc

    for base, dirs, names in os.walk(start, onerror=fail):
        directory = Path(base)
        if directory == start and folder == "paper_output":
            dirs[:] = [d for d in dirs if d not in {"handoff", "data_cleaned", "context", "step1", "quickstart"}]
        for name in sorted(dirs + names):
            no_links(directory / name)
        for name in sorted(names):
            path = directory / name
            if not path.is_file():
                raise ValueError(f"需要普通文件 {path}")
            yield path.relative_to(root).as_posix(), path


def inputs(root: Path) -> dict:
    return {name: sha256(path) for name, path in files(root, "problem_files")}


def output_role(name: str, result: str) -> str:
    path = Path(name)
    suffix = path.suffix.lower()
    if name in (result, METRICS, OUT + "results/model_results.json", OUT + "results/conclusions.json"):
        return "result"
    if name in (PLAN, OUT + "plan/model_route.json"):
        return "source"
    if name.endswith(".claims.json"):
        return "claims"
    if name.startswith(OUT + "qa/") and not name.startswith(OUT + "qa/rendered/"):
        return ""
    if suffix == ".py":
        return "code"
    if suffix in DOC and name != OUT + "OUTPUT_LAYOUT.md":
        return "doc"
    if suffix in IMAGE:
        return "figure"
    if suffix in TABLE:
        return "table"
    return ""


def sources(root: Path) -> list[dict]:
    path = inside(root, PLAN)
    if not path.is_file():
        return []
    data = load(path)
    cleaning = inside(root, CLEANING)
    datasets = load(cleaning).get("datasets", []) if cleaning.is_file() else []
    rows_by_table = {(item.get("path"), item.get("sheet")): item for item in datasets if isinstance(item, dict)}
    result = []
    for link in data.get("question_links", []):
        if not isinstance(link, dict):
            continue
        rows = [{k: row.get(k) for k in ("path", "sheet", "required_fields")}
                for row in (link.get("inputs") or []) if isinstance(row, dict)]
        for row in rows:
            sample = rows_by_table.get((row["path"], row["sheet"]), {})
            row.update({k: sample.get(k) for k in ("rows_before", "rows_after")})
        result.append({"question": link.get("question_id"), "inputs": rows})
    return result


def flatten(value, key=""):
    if isinstance(value, dict):
        for k, item in value.items():
            yield from flatten(item, key + "/" + k.replace("~", "~0").replace("/", "~1"))
    elif isinstance(value, list):
        for i, item in enumerate(value):
            yield from flatten(item, f"{key}/{i}")
    else:
        if isinstance(value, float) and not math.isfinite(value):
            raise ValueError(f"非有限结果 {key}")
        yield key, value


def unique_pairs(pairs):
    result = {}
    for key, val in pairs:
        if key in result:
            raise ValueError(f"JSON 重复键 {key}")
        result[key] = val
    return result


def read_facts(root: Path, name: str) -> dict:
    if not name:
        return {}
    value = json.loads(inside(root, name).read_text(encoding="utf-8-sig"), object_pairs_hook=unique_pairs)
    if name == METRICS:
        # Align by stable metric ID, not row order or run timestamp.
        facts = {}
        for row in value.get("items", []) if isinstance(value, dict) else []:
            if not isinstance(row, dict) or "value" not in row:
                raise ValueError("指标缺少值。")
            ident = row.get("metric_id") or f"{row.get('question_id')}/{row.get('metric_name')}"
            key = "/" + str(ident).replace("~", "~0").replace("/", "~1")
            if type(row["value"]) is float and not math.isfinite(row["value"]):
                raise ValueError(f"非有限指标 {key}")
            if key in facts:
                raise ValueError(f"指标 ID 重复 {key}")
            facts[key] = {k: row.get(k) for k in
                          ("value", "question_id", "metric_name", "unit", "source_table")}
        return facts
    if not isinstance(value, (dict, list)) or not value:
        raise ValueError("请交付非空 JSON 对象或数组。")
    facts = {key: {"value": val} for key, val in flatten(value)}
    if not facts:
        raise ValueError("JSON 缺少可核对的结果。")
    return facts


def snapshot(root: Path, result: str = "", entry: str = "", *, raw=None) -> dict:
    if not result and inside(root, METRICS).is_file():
        result = METRICS
    artifacts = {}
    for name, path in files(root, "paper_output"):
        role = output_role(name, result)
        if role:
            artifacts[name] = {"role": role, "sha256": sha256(path)}
    issues = []
    try:
        facts = read_facts(root, result)
    except (ValueError, OSError, RecursionError) as exc:
        facts = {}
        issues.append(f"{result} 无法核对 {exc}")
    try:
        links = sources(root)
    except (ValueError, OSError, TypeError, RecursionError) as exc:
        links = []
        issues.append(f"{PLAN} 无法核对 {exc}")
    return {"raw": inputs(root) if raw is None else raw, "artifacts": artifacts, "result": result,
            "entry": entry, "facts": facts, "sources": links, "issues": issues}


def changes(before: dict, after: dict) -> dict:
    return {k: "added" if k not in before else "removed" if k not in after else "modified"
            for k in sorted(before.keys() | after.keys())
            if k not in before or k not in after or before[k] != after[k]}


def compare(old: dict, live: dict, candidate: dict | None = None) -> dict:
    raw = changes(old["raw"], live["raw"])
    edits = changes(old["artifacts"], live["artifacts"])
    inventory = old["artifacts"] | live["artifacts"]
    altered = {inventory[p]["role"] for p in edits}
    upstream = bool(raw or altered & {"code", "source"})
    recalc = bool(upstream or altered & {"result", "table"} or candidate)
    impacted = {}
    if recalc or edits:
        for name, item in sorted(inventory.items()):
            role = item["role"]
            if recalc or name in edits or role in ("doc", "claims"):
                impacted[name] = {"role": role, "edit": edits.get(name, "unchanged")}
    linked = {r.get("path") for q in old["sources"] for r in q["inputs"]}
    linked_questions = [q["question"] for q in old["sources"] if any(i.get("path") in raw for i in q["inputs"])]
    if live["issues"]:
        action = "先修复损坏或缺失的交付文件。"
    elif upstream:
        action = "核对附件、来源和计算入口。重新计算并复核引用。" if not candidate else "已独立重算。按候选值复核文稿和图表。"
    elif recalc:
        action = "核对结果与表格来源，复跑后检查引用。"
    elif altered:
        action = "复查文稿或图形改动。正式稿需重新审计与渲染。"
    else:
        action = "交接记录中的文件与当前版本一致。"
    new = candidate["facts"] if candidate else live["facts"]
    delta = [{"key": k, "change": state, "before": old["facts"].get(k), "after": new.get(k)}
             for k, state in changes(old["facts"], new).items()]
    pending = bool(raw or edits or candidate or live["issues"])
    return {"status": "REVIEW_REQUIRED" if pending else "CURRENT", "action": action, "inputs": raw,
            "changed_files": edits, "impacted": impacted, "direct_questions": linked_questions,
            "unmapped_inputs": sorted(set(raw) - linked), "values": delta,
            "needs_recompute": upstream and not candidate, "issues": live["issues"],
            "candidate": candidate, "current_inputs": live["raw"]}


def numeric(value):
    return type(value) in (int, float) and (type(value) is int or math.isfinite(value))


def references(root: Path, report: dict, old: dict) -> tuple[list, dict]:
    """Plain text matches are hints only. Edit exact, explicitly bound values only in copies."""
    mapping = {d["key"]: d for d in report["values"]}
    watch = {}
    for key, item in old["facts"].items():
        if (key in mapping or report["needs_recompute"]) and numeric(item.get("value")):
            watch.setdefault(Decimal(str(item["value"])), []).append(key)
    hits, proposed = [], {}

    def replace(match):
        number, marker, key = match.groups()
        row = mapping.get(key) or {}
        before, after = (row.get("before") or {}).get("value"), (row.get("after") or {}).get("value")
        if numeric(before) and numeric(after) and Decimal(number.replace(",", "")) == Decimal(str(before)):
            return f"{after}{marker}"
        return match.group()

    for name, item in report["impacted"].items():
        if item["role"] != "doc" or Path(name).suffix.lower() not in {".md", ".tex", ".txt"}:
            continue
        path = inside(root, name)
        if not path.is_file():
            continue
        try:
            body = path.read_bytes().decode("utf-8")
        except UnicodeError:
            report["issues"].append(f"{name} 需人工检查编码和数值")
            continue
        for i, line in enumerate(body.splitlines(), 1):
            for match in re.finditer(NUMBER + r"[%％]?", line):
                value = match.group().replace(",", "")
                try:
                    number = Decimal(value.rstrip("%％"))
                    if value.endswith(("%", "％")):
                        number /= 100
                except ArithmeticError:
                    continue
                if number in watch:
                    hits.append({"path": name, "line": i, "token": match.group(), "keys": watch[number]})
        if report.get("candidate"):
            updated = BOUND.sub(replace, body)
            if updated != body:
                proposed[name] = updated.encode("utf-8")
    return hits, proposed


def show(item: dict | None) -> str:
    if item is None:
        return "∅"
    return f"{item.get('value')} {item.get('unit') or ''}".strip().replace("\n", " ")


def render(state: dict, report: dict | None = None) -> str:
    lines = ["# 换数复核" if report else "# 交接索引", ""]
    if report:
        if report["status"] == "CURRENT":
            return "# 交接版本一致\n\n" + report["action"] + "\n"
        lines += [report["action"], ""]
        if state.get("kind") == "legacy":
            lines += ["只有原件指纹来自旧清单。旧值和文稿取自首次发现变更时的现场文件，需确认所属版本。", ""]
        if report["candidate"]:
            lines += [f"候选目录 `{report['candidate']['directory']}`。原稿不变。", ""]
        elif report["needs_recompute"]:
            lines += ["原值待复核。尚无独立重算结果，磁盘上的数字可能仍来自旧版。", ""]
        for row in report["values"][:40]:
            lines.append(f"- `{row['key']}`　{show(row['before'])} → {show(row['after'])}")
        if len(report["values"]) > 40:
            lines.append("更多字段见 review.json。")
        lines += ["", "## 原件与计算范围", ""]
        for name, change in report["inputs"].items():
            lines.append(f"- {change}　`{name}`")
        lines += [f"- 已绑定的直接影响　{report['direct_questions'] or '未能定位'}",
                  f"- 需重新判断用途　{report['unmapped_inputs'] or '无'}",
                  "", "## 待核对文件", "", "包含间接影响的候选文件。未改动的文件也可能引用旧结果。", ""]
        for name, detail in report["impacted"].items():
            lines.append(f"- {LABEL[detail['role']]}　`{name}`　{detail['edit']}")
        lines += ["", "## 原文定位", "", "数值相同可能只是巧合。单位转换、近似值、图形和二进制文稿需另查。", ""]
        for hit in report.get("hits", [])[:50]:
            lines.append(f"- `{hit['path']}:{hit['line']}`　{hit['token']}　{', '.join(hit['keys'])}")
        lines += [f"- 带标记的建议稿　`{name}`" for name in report.get("proposals", [])]
        lines += report["issues"]
    else:
        lines += ["交接时点的快照。先运行 `handoff.py check`。有变更时以 `REVIEW.md` 的待核对清单为准。",
                  "记录只证明版本，不能证明计算正确。完整路径、指纹与字段见 `baseline.json`。", ""]
        if state.get("kind") == "legacy":
            lines += ["从旧清单恢复。文稿和结果按首次发现变动时的磁盘内容登记，原始版本需人工确认。", ""]
        if state["entry"]:
            lines.append(f"- 计算入口　`{state['entry']}`")
            if state.get("kind") == "quick":
                also = "".join(f' --also "{p}"' for p in state.get("also", []))
                lines.append(f'- 从项目根复跑前先审阅代码　`python "<SKILL_ROOT>/paper-workflow-orchestrator/scripts/handoff.py" '
                             f'run --entry "{state["entry"]}" --result "{state["result"]}"{also}`')
        if state["result"]:
            lines.append(f"- 指标　`{state['result']}`")
        for key, item in list(state["facts"].items())[:16]:
            table = item.get("source_table")
            source = table.get("path") if isinstance(table, dict) else ""
            lines.append(f"- `{key}`　{item.get('metric_name') or ''} {show(item)}　{source or ''}")
        for q in state["sources"]:
            for row in q["inputs"]:
                counts = f"{row['rows_before']} → {row['rows_after']} 行" if row.get("rows_before") is not None else ""
                lines.append(f"- {q['question']}　`{row['path']}`　{row['sheet'] or ''}　{row['required_fields'] or ''}　{counts}")
        lines += ["", "## 原件版本", ""]
        lines += [f"- `{p}`　`{v}`" for p, v in state["raw"].items()]
        lines += ["", "## 交接文件", ""]
        lines += [f"- {LABEL[a['role']]}　`{p}`" for p, a in state["artifacts"].items() if a["role"] in ("doc", "figure", "table")]
    return "\n".join(lines).rstrip() + "\n"
