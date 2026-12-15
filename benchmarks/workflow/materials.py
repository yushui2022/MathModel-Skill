"""Show verbatim session and user prompts, or export all synthetic inputs."""
from __future__ import annotations

import argparse
import tempfile
from pathlib import Path

from cases import CASES, NAMES, make, requested
from trials import HERE, put, session


def build():
    out = ["# 实际提示语", "", ("每个项目另收到[统一启动说明](PROTOCOL.md)。"
           "以下会话说明由 [trials.py](trials.py) 生成，两个安装组相同。"
           "接手时沿用首交的题面和原组交付，增加受保护的编辑批注和展示材料。"
           "不给求解者评分标准、变更清单或参考答案。"), ""]
    for stage, label in (("initial", "首交"), ("handoff", "换人后")):
        for arm, name in (("plain", "无 Skill"), ("dev8", "两个安装组")):
            text = session({"stage": stage, "arm": arm})
            out += [f"## {label} · {name}", "", "```text", text.rstrip(), "```", ""]
    with tempfile.TemporaryDirectory() as tmp:
        for index, case in enumerate(CASES):
            path = Path(tmp) / case
            make(path, case, 0)
            body = (path / "题面.md").read_text(encoding="utf-8")
            variant = "要求留版本证据" if requested(case) else "普通交付"
            out += [f"## {case}", "", f"{NAMES[index % 6]} · {variant}", "", "```text", body.rstrip(), "```", ""]
    return "\n".join(out)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--export", type=Path, help="Save only the input files to a new folder")
    group.add_argument("--write", action="store_true")
    args = parser.parse_args()
    if args.export:
        args.export.mkdir(parents=True, exist_ok=False)
        for case in CASES:
            for b, name in enumerate(("initial", "handoff", "unseen")):
                make(args.export / case / name, case, b)
        return
    path = HERE / "PROMPTS.md"
    if args.write:
        put(path, build())
    elif path.read_text(encoding="utf-8") != build():
        raise SystemExit("Prompts no longer match session inputs.")
    print("Verified prompts for all arms, stages and cases.")


if __name__ == "__main__":
    main()
