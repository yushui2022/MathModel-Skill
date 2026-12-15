"""A stop point is a routing instruction, never an exemption from formal gates."""
from __future__ import annotations

from pathlib import Path

from installation import atomic_json, inside, load

GOAL = "paper_output/context/workflow_scope.json"
# No saved scope means the original S0–S8 diagnostic, including older smoke tests.
TARGETS = {"review": "S1", "analysis": "S6", "short-report": "S8", "competition": "S8"}
PAPERS = {"short-report": "SHORT_REPORT_ONLY", "competition": "STANDARD_COMPETITION_CHECKS"}
STOPS = {
    "review": ("REVIEW_ONLY", "已完成题面与附件核对。交付逐问来源和疑点，到此停止。"),
    "analysis": ("ANALYSIS_ONLY", "S6 证据已核对。交付计算入口、简报和来源，不进入论文写作。"),
}


def set_goal(root: Path, scope: str) -> None:
    data = {"scope": scope, "through": TARGETS[scope]}
    path = inside(root, GOAL)
    path.parent.mkdir(parents=True, exist_ok=True)
    atomic_json(path, data)


def read_goal(root: Path) -> str:
    path = inside(root, GOAL)
    if not path.exists():
        return ""
    data = load(path)
    scope = data.get("scope")
    if not isinstance(scope, str) or scope not in TARGETS or data.get("through") != TARGETS[scope]:
        raise ValueError("交付范围记录无效，请用 preflight_check.py --scope 重新指定。")
    return scope
