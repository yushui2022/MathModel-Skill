"""Show the exact prompts, or export the synthetic files without any installation."""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from prepare import PLAIN, SESSION, SKILL
from tasks import CASES, ROUNDS, generate

HERE = Path(__file__).resolve().parent


def prompts():
    lines = [
        "# 本轮实际提示语", "",
        "每个项目只收到一条[启动说明](PROTOCOL.md)、一份会话说明和自己的题面与附件。"
        "下文从[生成器](tasks.py)和[会话模板](prepare.py)逐字提取。同一类题的两套原题文字相同，附件数值不同。",
        "", "## 启动后读取的 SESSION.md", "",
    ]
    for label, condition in (("无 Skill", PLAIN), ("两个安装版", SKILL)):
        lines += [f"### {label}", "", "```text", SESSION.format(condition=condition).rstrip(), "```", ""]
    with tempfile.TemporaryDirectory() as tmp:
        for case in CASES:
            files = []
            for r in ROUNDS:
                folder = Path(tmp) / f"{case}-{r}"
                generate(folder, case, r)
                files.append((folder / "题面.md").read_text(encoding="utf-8"))
            if len(set(files)) != 1:
                raise ValueError("Prompts differ within a task family")
            names = "、".join(f"`{p.name}`" for p in sorted(folder.iterdir()) if p.name != "题面.md")
            lines += [f"## {files[0].splitlines()[0].removeprefix('# ')}", "", f"附件为 {names}。",
                      "", "```text", files[0].rstrip(), "```", ""]
    lines.append("另见[完整论文补充题](contest/problem/赛题.md)。")
    return "\n".join(lines) + "\n"


def export(dest):
    dest.mkdir(parents=True, exist_ok=False)
    for case in CASES:
        for r in ROUNDS:
            for changed in ((False, True) if case != "report" else (False,)):
                kind = "replacement" if changed else "original"
                generate(dest / kind / f"{case}-{r}" / "problem_files", case, r, changed)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--export", type=Path, help="Write 12 original and 10 replacement sets to a new directory")
    mode.add_argument("--write", action="store_true", help="Regenerate PROMPTS.md")
    args = parser.parse_args()
    if args.export:
        export(args.export)
    elif args.write:
        (HERE / "PROMPTS.md").write_bytes(prompts().encode())
    elif prompts() != (HERE / "PROMPTS.md").read_text(encoding="utf-8"):
        raise SystemExit("Published prompts differ from the generator.")
