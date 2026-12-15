import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    os.environ["PYTHONUTF8"] = "1"
    os.environ["PYTHONIOENCODING"] = "utf-8"
    parser = argparse.ArgumentParser(description="Manifest-bound data import and plotting.")
    parser.add_argument("--project-root", type=Path, default=Path.cwd())
    parser.add_argument("--plan-only", action="store_true",
                        help="Run diagnostics, import and per-question planning without plotting.")
    args = parser.parse_args()
    root = args.project_root.resolve()
    scripts = Path(__file__).resolve().parent
    # Plans must use the actual current sheet outputs, not guessed first-sheet paths.
    steps = ["robust_loader.py", "clean_data.py", "build_data_visualization_plan.py"]
    if not args.plan_only:
        steps.extend(["visualize_data.py", "generate_paper_figures_from_plan.py"])
    for name in steps:
        print(f"=== {name} ===", flush=True)
        completed = subprocess.run([sys.executable, str(scripts / name)], cwd=root, check=False)
        if completed.returncode:
            print(f"[FAIL] {name}; downstream steps were not run.")
            return completed.returncode
        if name == "build_data_visualization_plan.py":
            plan = json.loads((root / "paper_output/plan/data_plan.json").read_text(encoding="utf-8"))
            if any(link["binding_status"] == "needs_binding" for link in plan["question_links"]):
                print("[REVIEW] Resolve data_source/sheet in model_route.json and rebuild the plans.")
                return 1
    print("[PASS] Data helper pipeline; confirm field semantics before modeling.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
