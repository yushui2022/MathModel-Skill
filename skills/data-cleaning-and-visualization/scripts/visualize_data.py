import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from pathlib import Path
import re
from paper_figure_templates import set_paper_style
from data_inputs import configure_utf8_stdio, current_cleaning_report, identifier_candidate, project_path, read_cleaned_csv

INPUT_DIR = Path("paper_output/data_cleaned")
OUTPUT_DIR = Path("paper_output/figures")

def filename(name):
    # Units like kg/day are column labels, not paths.
    return re.sub(r'[^\w.-]+', '_', str(name))[:48]


def visualize_dataset(file_path: Path, padded=()):
    print(f"📊 正在可视化: {file_path.name} ...")

    try:
        df = read_cleaned_csv(file_path)
        for name in df.columns:
            if name in padded or identifier_candidate(name, df[name]):
                continue
            values = df[name].replace(r"^\s*$", np.nan, regex=True)
            numeric = pd.to_numeric(values, errors="coerce")
            if numeric.notna().any() and numeric.notna().equals(values.notna()):
                df[name] = numeric

        dataset_output_dir = OUTPUT_DIR / file_path.stem
        dataset_output_dir.mkdir(parents=True, exist_ok=True)

        num_cols = df.select_dtypes(include=[np.number]).columns
        cat_cols = df.select_dtypes(exclude=[np.number]).columns

        MAX_COLS = 20
        for i, col in enumerate(num_cols):
            if i >= MAX_COLS:
                break
            plt.figure(figsize=(10, 6))
            sns.histplot(df[col], kde=True, bins=30)
            plt.title(f"{col} 分布图")
            plt.xlabel(col)
            plt.ylabel("频数")
            plt.tight_layout()
            plt.savefig(dataset_output_dir / f"dist_{i}_{filename(col)}.png", dpi=300)
            plt.close()

        if len(num_cols) > 1:
            plt.figure(figsize=(12, 10))
            corr = df[num_cols].corr()
            mask = np.triu(np.ones_like(corr, dtype=bool))
            sns.heatmap(corr, mask=mask, annot=True, fmt=".2f", cmap='coolwarm',
                        linewidths=0.5, square=True, cbar_kws={"shrink": .5})
            plt.title("变量相关性热力图")
            plt.tight_layout()
            plt.savefig(dataset_output_dir / "correlation_heatmap.png", dpi=300)
            plt.close()

        if len(num_cols) > 1:
            variances = df[num_cols].var()
            top_cols = variances.nlargest(5).index.tolist()

            if len(top_cols) > 1:
                sns.pairplot(df[top_cols], kind='scatter', diag_kind='kde', plot_kws={'alpha': 0.6})
                plt.savefig(dataset_output_dir / "pairplot_top5.png", dpi=300)
                plt.close()

        for i, col in enumerate(cat_cols):
            if i >= MAX_COLS:
                break
            if df[col].nunique() > 50:
                continue

            plt.figure(figsize=(10, 6))
            val_counts = df[col].value_counts().nlargest(20)
            sns.barplot(x=val_counts.index, y=val_counts.values)
            plt.title(f"{col} 频数统计 (Top 20)")
            plt.xlabel(col)
            plt.ylabel("频数")
            plt.xticks(rotation=45)
            plt.tight_layout()
            plt.savefig(dataset_output_dir / f"cat_{i}_{filename(col)}.png", dpi=300)
            plt.close()

        print(f"✅ 可视化完成: 已保存至 {dataset_output_dir}")

    except Exception as e:
        print(f"[FAIL] {file_path.name}: {e}")
        return False
    finally:
        plt.close("all")
    return True

def main():
    configure_utf8_stdio()
    if not INPUT_DIR.exists():
        print(f"⚠️ 找不到清洗后的数据目录: {INPUT_DIR}")
        print("请先运行数据清洗脚本 (clean_data.py)。")
        return 1

    root = Path.cwd().resolve()
    try:
        report = current_cleaning_report(root)
        files = [(project_path(root, item["cleaned_output"]),
                  {h["field"] for h in item.get("parsing", {}).get("display_hints", []) if h["kind"] == "zero_padded"})
                 for item in report["datasets"]]
    except (ValueError, OSError, KeyError) as exc:
        print(f"[FAIL] {exc}")
        return 1

    if not files:
        print(f"⚠️ {INPUT_DIR} 下没有 CSV 文件。")
        return

    set_paper_style()

    print(f"📄 找到 {len(files)} 个已清洗的数据文件。")

    for path, padded in files:
        if not visualize_dataset(path, padded):
            return 1

    print("\n✨ 所有可视化任务已完成。")

if __name__ == "__main__":
    raise SystemExit(main())
