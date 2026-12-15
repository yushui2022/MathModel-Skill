import json
from datetime import datetime
from pathlib import Path
from typing import Any

from data_inputs import configure_utf8_stdio, current_cleaning_report, project_path, read_cleaned_csv, validate_handoff
from paper_figure_templates import infer_template, plot_figure_spec


BASE_DIR = Path.cwd().resolve()
OUTPUT_DIR = BASE_DIR / "paper_output"
PLAN_DIR = OUTPUT_DIR / "plan"
VISUALIZATION_PLAN_FILE = PLAN_DIR / "visualization_plan.json"
FIGURE_INDEX_FILE = OUTPUT_DIR / "figure_index.json"
GENERATED_BY = "data-cleaning-and-visualization/scripts/generate_paper_figures_from_plan.py"


def now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def load_json(path: Path) -> dict[str, Any] | None:
    if not path.exists():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def resolve_path(value: Any) -> Path | None:
    text = str(value or "").strip().replace("\\", "/")
    if not text:
        return None
    path = Path(text)
    return path if path.is_absolute() else BASE_DIR / path


def index_item(
    spec: dict[str, Any],
    exists: bool,
    message: str = "",
    template: str = "",
    *,
    ok: bool = False,
    placeholder: bool = False,
) -> dict[str, Any]:
    output_path = str(spec.get("output_path") or "").replace("\\", "/")
    return {
        "figure_id": spec.get("figure_id"),
        "path": output_path,
        "title": spec.get("title"),
        "question_id": spec.get("question_id"),
        "planned": True,
        "exists": exists,
        "ok": ok,
        "placeholder": placeholder,
        "status": "needs_review" if ok and exists and not placeholder else "placeholder",
        "evidence_role": "exploratory",
        "used_in": spec.get("paper_usage"),
        "chart_type": spec.get("chart_type"),
        "template": template,
        "source": spec.get("data_source"),
        "inputs": spec.get("inputs", []),
        "message": message,
    }


def generate_one(spec: dict[str, Any]) -> dict[str, Any]:
    output_path = resolve_path(spec.get("output_path"))
    if output_path is None:
        return index_item(spec, False, "missing output_path")

    data_path = resolve_path(spec.get("data_source"))
    if data_path is None:
        return index_item(spec, False, "missing data_source")

    if len(spec.get("inputs", [])) > 1:
        return index_item(spec, False, "Join the declared sources in task-specific code", placeholder=True)
    # A raw column pair cannot stand in for model predictions, residuals or experiments.
    if infer_template(spec) in {"sensitivity_curve", "prediction_comparison", "residual_distribution",
                                 "model_comparison", "weight_bar", "score_ranking"}:
        return index_item(spec, False, "Requires actual model or experiment outputs", placeholder=True)
    df = read_cleaned_csv(data_path)
    if df.empty:
        return index_item(spec, False, "No data rows", placeholder=True)
    source = (spec.get("inputs") or [{"path": data_path.name}])[0]
    source_label = Path(source["path"]).name
    if source.get("sheet"):
        source_label += " / " + source["sheet"]
    preview = {**spec, 'title': f"{spec['question_id']} · {spec.get('title', '')}（探索草图，非正式结果）",
               'subtitle': f"{source_label}   ·   字段与单位待核对"}
    result = plot_figure_spec(df, preview, output_path)
    return index_item(
        spec,
        bool(Path(result.get("path", "")).exists()),
        str(result.get("message") or ""),
        str(result.get("template") or ""),
        ok=bool(result.get("ok")),
        placeholder=bool(result.get("placeholder")),
    )


def main() -> int:
    configure_utf8_stdio()
    plan = load_json(VISUALIZATION_PLAN_FILE)
    if plan is None:
        print(f"⚠️ 未找到图表规划：{VISUALIZATION_PLAN_FILE}")
        return 0

    figures = plan.get("figures")
    if not isinstance(figures, list) or not figures:
        print("⚠️ visualization_plan.json 中没有 figures[]，跳过论文级图表模板。")
        return 0

    try:
        report = current_cleaning_report(BASE_DIR)
        validate_handoff(BASE_DIR, report)
        allowed = {item["cleaned_output"] for item in report["datasets"]}
        for spec in figures:
            if spec.get("data_source") and spec["data_source"] not in allowed:
                raise ValueError("Figure refers to a different import")
            output = project_path(BASE_DIR, spec["output_path"])
            if not output.is_relative_to(OUTPUT_DIR / "figures"):
                raise ValueError("Expected output below paper_output/figures/")
    except (ValueError, OSError, TypeError, AttributeError, KeyError) as exc:
        print(f"[FAIL] {exc}")
        return 1
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    indexed = []
    generated = 0
    for spec in figures:
        if not isinstance(spec, dict):
            continue
        item = generate_one(spec)
        indexed.append(item)
        if item.get("exists"):
            generated += 1

    figure_index = {
        "schema_version": "1.0",
        "generated_by": GENERATED_BY,
        "generated_at": now(),
        "source": "paper_output/plan/visualization_plan.json",
        "figures": indexed,
        "note": "这些图是论文级图表样板。真实赛题应结合模型输出和字段含义二次修改，不应把模板图直接当作最终计算结论。",
    }
    FIGURE_INDEX_FILE.write_text(json.dumps(figure_index, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"✅ 论文级图表模板已生成：{generated}/{len(indexed)}")
    print(f"✅ 图表索引已更新：{FIGURE_INDEX_FILE}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
