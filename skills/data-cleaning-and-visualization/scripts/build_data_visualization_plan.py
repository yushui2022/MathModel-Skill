import json
from datetime import datetime
from pathlib import Path
from typing import Any

from data_inputs import (bind_question, configure_utf8_stdio, current_cleaning_report,
                         identifier_candidate, plan_inputs, project_path, read_cleaned_csv)


BASE_DIR = Path.cwd().resolve()
OUTPUT_DIR = BASE_DIR / "paper_output"
PLAN_DIR = OUTPUT_DIR / "plan"
PROBLEM_ANALYSIS_FILE = OUTPUT_DIR / "step1" / "problem_analysis.json"
MODEL_ROUTE_FILE = PLAN_DIR / "model_route.json"
DATA_PLAN_FILE = PLAN_DIR / "data_plan.json"
VISUALIZATION_PLAN_FILE = PLAN_DIR / "visualization_plan.json"
FIGURE_INDEX_FILE = OUTPUT_DIR / "figure_index.json"
GENERATED_BY = "data-cleaning-and-visualization/scripts/build_data_visualization_plan.py"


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


def dataset_profile(dataset: dict) -> dict:
    import pandas as pd

    df = read_cleaned_csv(project_path(BASE_DIR, dataset["cleaned_output"]), limit=500)
    if list(df.columns) != dataset["columns"] or len(df) != min(500, dataset["rows_after"]):
        raise ValueError(f"Cleaned rows/columns disagree with report: {dataset['cleaned_output']}")
    parsing = dataset.get("parsing", {})
    hints = parsing.get("display_hints", [])
    padded = {h["field"] for h in hints if h["kind"] == "zero_padded"}
    numeric, categorical, identifiers = [], [], []
    for name in df.columns:
        series = df[name][df[name].str.strip() != ""]
        if name in padded or identifier_candidate(name, series):
            identifiers.append(name)
            categorical.append(name)
        elif len(series) and pd.to_numeric(series, errors="coerce").notna().all():
            numeric.append(name)
        else:
            categorical.append(name)
    return {
        "path": dataset["path"], "sheet": dataset.get("sheet"),
        "type": Path(dataset["path"]).suffix.lstrip("."),
        "role": "主建模数据" if "problem_files" in Path(dataset["path"]).parts else "补充数据",
        "readable": True, "rows_sampled": len(df), "rows": dataset["rows_after"],
        "columns": dataset["columns"], "numeric_columns": numeric,
        "categorical_columns": categorical, "identifier_candidates": identifiers,
        "display_hints": hints, "sheet_state": parsing.get("sheet_state"),
        "semantic_validation": dataset.get("semantic_validation"),
        "cleaned_output": dataset["cleaned_output"],
    }


def normalize_question_id(value: Any, index: int) -> str:
    return str(value or f"Q{index}").strip().upper()


def questions_from_contracts(
    analysis: dict[str, Any] | None,
    model_route: dict[str, Any] | None,
) -> list[dict[str, Any]]:
    route_questions = model_route.get("questions") if isinstance(model_route, dict) else None
    if isinstance(route_questions, list) and route_questions:
        result = []
        for index, question in enumerate(route_questions, start=1):
            if isinstance(question, dict):
                result.append(
                    {
                        **question,
                        "question_id": normalize_question_id(
                            question.get("question_id") or question.get("id"),
                            index,
                        ),
                    }
                )
        return result

    analysis_questions = analysis.get("questions") if isinstance(analysis, dict) else None
    if isinstance(analysis_questions, list) and analysis_questions:
        result = []
        for index, question in enumerate(analysis_questions, start=1):
            if not isinstance(question, dict):
                continue
            suggestions = question.get("figure_suggestions") if isinstance(question.get("figure_suggestions"), list) else []
            result.append(
                {
                    **question,
                    "question_id": normalize_question_id(question.get("id") or question.get("question_id"), index),
                    "title": question.get("title") or f"问题{index}",
                    "task_type": question.get("task_type") or "综合建模/统计分析",
                    "figures": [
                        {
                            "figure_id": f"fig_q{index}_{fig_index}",
                            "title": str(title),
                            "purpose": f"支撑Q{index}的结果、验证或敏感性分析",
                            "expected_path": f"paper_output/figures/fig_q{index}_{fig_index}.png",
                        }
                        for fig_index, title in enumerate(suggestions or ["数据概览图", "结果对比图"], start=1)
                    ],
                    "paper_sections": [f"问题{index}结果分析"],
                }
            )
        return result

    return [
        {
            "question_id": "Q1",
            "title": "问题一",
            "task_type": "综合建模/统计分析",
            "figures": [
                {
                    "figure_id": "fig_q1_1",
                    "title": "数据概览图",
                    "purpose": "支撑问题一的数据理解与结果展示",
                    "expected_path": "paper_output/figures/fig_q1_1.png",
                }
            ],
            "paper_sections": ["问题一结果分析"],
        }
    ]


def choose_x_column(dataset: dict[str, Any] | None) -> str:
    if not dataset:
        return ""
    columns = [str(col) for col in dataset.get("columns", [])]
    categorical = [str(col) for col in dataset.get("categorical_columns", [])]
    patterns = ("year", "date", "time", "month", "day", "年份", "年度", "日期", "时间", "月份")
    for column in columns:
        lower = column.lower()
        if any(pattern in lower or pattern in column for pattern in patterns):
            return column
    numeric = dataset.get("numeric_columns", [])
    if len(numeric) >= 2:
        return numeric[0]
    if categorical:
        return categorical[0]
    return columns[0] if columns else ""


def choose_y_columns(dataset: dict[str, Any] | None, x_column: str) -> list[str]:
    if not dataset:
        return []
    numeric = [str(col) for col in dataset.get("numeric_columns", []) if str(col) != x_column]
    return numeric[:3]


def chart_type(task_type: str, title: str, x_column: str, y_columns: list[str]) -> str:
    title_text = str(title)
    text = f"{task_type} {title}"
    if "残差" in title_text or "误差分布" in title_text:
        return "residual_distribution"
    if "敏感性" in title_text or "灵敏度" in title_text or "扰动" in title_text:
        return "sensitivity_curve"
    if any(word in title_text for word in ("模型对比", "方案对比", "结果对比", "对照")):
        return "model_comparison"
    if "权重" in title_text:
        return "weight_bar"
    if "得分" in title_text or "排序" in title_text or "排名" in title_text:
        return "score_ranking"
    if "热力" in title_text or "热图" in title_text or "矩阵" in title_text:
        return "heatmap"
    if "真实值" in title_text or "预测值" in title_text or "预测" in title_text or "预报" in title_text:
        return "prediction_comparison"
    if "分类" in text or "识别" in text:
        return "bar"
    if "聚类" in text or "分群" in text:
        return "scatter"
    if "评价" in text or "排序" in text or "优化" in text or "规划" in text:
        return "bar"
    if "预测" in text or "回归" in text or "趋势" in text:
        return "line" if x_column else "scatter"
    if len(y_columns) >= 2:
        return "line"
    return "bar"


def template_hint(chart_type_value: str) -> str:
    hints = {
        "prediction_comparison": "plot_prediction_comparison",
        "residual_distribution": "plot_residual_distribution",
        "sensitivity_curve": "plot_sensitivity_curve",
        "model_comparison": "plot_model_comparison",
        "weight_bar": "plot_weight_bar",
        "score_ranking": "plot_score_ranking",
        "heatmap": "plot_heatmap",
        "scatter": "plot_scatter",
        "bar": "plot_bar",
        "line": "plot_generic_line",
    }
    return hints.get(chart_type_value, "plot_generic_line")


def first_paper_usage(question: dict[str, Any]) -> str:
    sections = question.get("paper_sections")
    if isinstance(sections, list):
        for section in sections:
            text = str(section)
            if "结果" in text or "检验" in text:
                return text
        if sections:
            return str(sections[0])
    return str(question.get("title") or "结果分析")


def build_data_plan(
    data_files: list[dict[str, Any]],
    questions: list[dict[str, Any]],
) -> dict[str, Any]:
    question_links = []
    for question in questions:
        qid = str(question.get("question_id") or "")
        task_type = str(question.get("task_type") or "综合建模/统计分析")
        outputs = ["结果表", "误差指标表"]
        if "优化" in task_type or "规划" in task_type:
            outputs = ["方案对比表", "约束满足表"]
        elif "评价" in task_type or "排序" in task_type:
            outputs = ["指标权重表", "综合得分表"]
        binding = bind_question(BASE_DIR, question, data_files)
        question_links.append(
            {
                "question_id": qid,
                **binding,
                "required_fields": binding["inputs"][0]["required_fields"] if binding["inputs"] else [],
                "expected_outputs": outputs,
            }
        )

    return {
        "schema_version": "1.1",
        "generated_by": GENERATED_BY,
        "generated_at": now(),
        "source_contracts": [
            "paper_output/step1/problem_analysis.json",
            "paper_output/plan/model_route.json",
        ],
        "data_files": data_files,
        "question_links": question_links,
        "note": "本文件是数据处理交接单，用于指导 Agent 按当前赛题二次生成或修改清洗与建模代码。",
    }


def build_visualization_plan(
    data_plan: dict[str, Any],
    questions: list[dict[str, Any]],
) -> dict[str, Any]:
    profiles = {item["cleaned_output"]: item for item in data_plan["data_files"]}
    figures: list[dict[str, Any]] = []
    for question, link in zip(questions, data_plan["question_links"], strict=True):
        data_source = link["inputs"][0]["cleaned_output"] if link["inputs"] else ""
        dataset = profiles.get(data_source)
        # A task-specific field list should not silently pull unrelated columns into a chart.
        if dataset and link["required_fields"]:
            fields = link["required_fields"]
            dataset = {**dataset, **{key: [c for c in fields if c in dataset[key]]
                                    for key in ("columns", "numeric_columns", "categorical_columns")}}
        x_column = choose_x_column(dataset)
        y_columns = choose_y_columns(dataset, x_column)
        qid = str(question.get("question_id") or "Q1")
        task_type = str(question.get("task_type") or "综合建模/统计分析")
        raw_figures = question.get("figures")
        if not isinstance(raw_figures, list) or not raw_figures:
            raw_figures = [
                {
                    "figure_id": f"fig_{qid.lower()}_1",
                    "title": f"{qid}结果对比图",
                    "purpose": f"支撑{qid}的模型结果、验证或敏感性分析",
                    "expected_path": f"paper_output/figures/fig_{qid.lower()}_1.png",
                }
            ]
        for index, raw_figure in enumerate(raw_figures, start=1):
            if isinstance(raw_figure, dict):
                figure_id = str(raw_figure.get("figure_id") or f"fig_{qid.lower()}_{index}")
                title = str(raw_figure.get("title") or f"{qid}图表{index}")
                purpose = str(raw_figure.get("purpose") or f"支撑{qid}的模型结果、验证或敏感性分析")
                output_path = str(raw_figure.get("expected_path") or f"paper_output/figures/{figure_id}.png")
            else:
                figure_id = f"fig_{qid.lower()}_{index}"
                title = str(raw_figure)
                purpose = f"支撑{qid}的模型结果、验证或敏感性分析"
                output_path = f"paper_output/figures/{figure_id}.png"
            chart_type_value = chart_type(task_type, title, x_column, y_columns)
            if dataset and chart_type_value in {"line", "bar"} and y_columns:
                if x_column in dataset["numeric_columns"] and not any(
                        word in x_column.lower() for word in ("year", "month", "day", "time", "年", "月", "日", "时间")):
                    chart_type_value = "scatter"
                elif x_column in dataset["identifier_candidates"]:
                    chart_type_value = "bar"
            figures.append(
                {
                    "figure_id": figure_id,
                    "status": "needs_review",
                    "evidence_role": "exploratory",
                    "question_id": qid,
                    "title": title,
                    "chart_type": chart_type_value,
                    "template_hint": template_hint(chart_type_value),
                    "data_source": data_source,
                    "binding_status": link["binding_status"],
                    "inputs": link["inputs"],
                    "candidate_x": x_column,
                    "candidate_y": y_columns[:1],
                    "numeric_columns": dataset["numeric_columns"] if dataset else [],
                    "purpose": purpose,
                    "output_path": output_path.replace("\\", "/"),
                    "paper_usage": first_paper_usage(question),
                }
            )

    return {
        "schema_version": "1.1",
        "generated_by": GENERATED_BY,
        "generated_at": now(),
        "source_contracts": [
            "paper_output/plan/model_route.json",
            "paper_output/plan/data_plan.json",
        ],
        "figures": figures,
        "note": "本文件只规划图表证据，不承诺固定代码可直接适配所有赛题。",
    }


def build_figure_index(visualization_plan: dict[str, Any]) -> dict[str, Any]:
    figures = []
    for item in visualization_plan.get("figures", []):
        if not isinstance(item, dict):
            continue
        path = str(item.get("output_path") or "").replace("\\", "/")
        figures.append(
            {
                "figure_id": item.get("figure_id"),
                "path": path,
                "title": item.get("title"),
                "question_id": item.get("question_id"),
                "planned": True,
                "source": item.get("data_source"),
                "inputs": item.get("inputs", []),
                "status": "needs_review",
                "evidence_role": "exploratory",
                "exists": bool(path and (BASE_DIR / path).exists()),
                "used_in": item.get("paper_usage"),
            }
        )
    return {
        "schema_version": "1.1",
        "generated_by": GENERATED_BY,
        "generated_at": now(),
        "figures": figures,
    }


def main() -> int:
    configure_utf8_stdio()
    try:
        hashes = plan_inputs(BASE_DIR)
        analysis = load_json(PROBLEM_ANALYSIS_FILE)
        model_route = load_json(MODEL_ROUTE_FILE)
        if MODEL_ROUTE_FILE.exists() and model_route is None:
            raise ValueError("Invalid model_route.json")
        report = current_cleaning_report(BASE_DIR)
        data_files = [dataset_profile(dataset) for dataset in report["datasets"]]
        if hashes != plan_inputs(BASE_DIR):
            raise ValueError("Inputs changed while planning")
    except (ValueError, OSError, KeyError, TypeError) as exc:
        print(f"[FAIL] Run clean_data.py and verify current inputs: {exc}")
        return 1

    questions = questions_from_contracts(analysis, model_route)
    data_plan = build_data_plan(data_files, questions)
    visualization_plan = build_visualization_plan(data_plan, questions)
    data_plan["input_hashes"] = visualization_plan["input_hashes"] = hashes
    for link in data_plan["question_links"]:
        if link["binding_status"] == "needs_binding":
            print(f"[REVIEW] {link['question_id']}: {link['reason']}")
    figure_index = build_figure_index(visualization_plan)

    PLAN_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    DATA_PLAN_FILE.write_text(json.dumps(data_plan, ensure_ascii=False, indent=2), encoding="utf-8")
    VISUALIZATION_PLAN_FILE.write_text(json.dumps(visualization_plan, ensure_ascii=False, indent=2), encoding="utf-8")
    FIGURE_INDEX_FILE.write_text(json.dumps(figure_index, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"✅ 已生成数据处理计划：{DATA_PLAN_FILE}")
    print(f"✅ 已生成图表规划：{VISUALIZATION_PLAN_FILE}")
    print(f"✅ 已生成图表索引：{FIGURE_INDEX_FILE}")
    print(f"   数据文件数量：{len(data_files)}，计划图表数量：{len(figure_index.get('figures', []))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
