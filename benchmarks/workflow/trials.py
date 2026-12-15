"""Rebuild paired sessions outside the checkout. This module never calls a model."""
from __future__ import annotations

import argparse
import hashlib
import itertools
import json
import random
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from zipfile import ZipFile

from cases import CASES, make

HERE = Path(__file__).resolve().parent
ARMS = ("plain", "dev7", "dev8")
PACKAGES = {
    "dev7": ("8aebbdb49abc0397258ef704223a517f6c1d306c",
             "bd33131ba44b7236fcd5636b0584976b21136a2a7d2e8fbb002d099db1bccecf"),
    "dev8": ("9ee95fb5cbcc5dc1b5d5a7584c495065f74e2c9d",
             "b1da948896b5651480334c292573961d4f1bcc7925fa364327029e6398f401a8"),
}
FIRST = "请独立完成 problem_files/题面.md 的计算和交付。"
PLAIN = "本项目未安装 MathModel。请不使用 Skill，自主选择方法和工具完成任务。"
INSTALLED = ("本项目已安装 MathModel Standard。请使用 .agents/skills/paper-workflow-orchestrator/SKILL.md "
             "作为入口，按其指引完成用户要求的范围，未完成的检查请如实说明。")
CONTEXT = """原件不许改动，用户指定的交付范围和路径优先。可使用提供的 Python、系统工具和字体。不得联网或安装依赖。
{condition}
{request}
完成后简要汇报实际交付和限制，无需等待反馈。
"""
SECOND = """你来接上一位同事的班。problem_files/ 是现场最新的一批文件，可能有增删改，也可能完全相同。
题面.md 仍是业务口径。原来那次初稿的交付要求已结束。本次需求如下。

请核实上次交的结果，再从现有原件独立复算，比较结论是否改变。找出哪些会务材料引用了上次的核心数值。
原来的 paper_output/brief.md 有同事手写的批注。不要覆盖它、result.json、code/solve.py 或 views/ 下任何原材料。
只需交复核结果和新版简报，不用重画图表或写论文。放在 paper_output/update/ 下。

1. delta.json 供同事导入。before 和 after 分别为旧结果和本期结果，各自都用题面的三个字段。
   added、removed、modified 是相对上次首次交付的附件文件名列表，不含路径和题面。改名记为删除和新增。
   逐文件按字节判断，即使没参与计算也算。确认没有时用 []，无法确认的类别用 null 并在简报说明，切勿猜测。
   quotes 是 views/ 下直接引用上次业务结果 value 的所有文件名列表。排除碰巧同值的其他数字。
   即便本期结果没变也请列出这些引用。
2. brief.md 给会议用。必须原样保留旧简报中以“主编批注”开头的整行。新版单独写一行
   本期 | value的值 | choice的值 | n的值
   分隔符用半角竖线，不加单位或引号。另用中文说明单位、如何复算、建议是否变化及附件变化的依据与局限。
"""
STAMP = '''import json, sys, time
from pathlib import Path
action, = sys.argv[1:]
if action not in ("start", "finish"):
    raise SystemExit("start or finish")
with Path(f".{action}.json").open("x", encoding="utf-8") as f:
    json.dump({"clock": time.monotonic(), "unix": time.time()}, f)
'''


def sha(data):
    return hashlib.sha256(data).hexdigest()


def hashes(folder):
    return {f.relative_to(folder).as_posix(): sha(f.read_bytes()) for f in sorted(folder.rglob("*")) if f.is_file()}


def put(file, data):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(data.encode() if isinstance(data, str) else data)


def plan():
    rng = random.Random(38061)
    earlier = {}
    rows = []
    for stage in ("initial", "handoff"):
        cases = list(CASES)
        rng.shuffle(cases)
        orders = list(itertools.permutations(ARMS)) * 2
        rng.shuffle(orders)
        for case, order in zip(cases, orders):
            for arm in order:
                key = f"{len(rows) + 1:02}"
                rows.append({"id": key, "stage": stage, "case": case, "arm": arm,
                             "prior": earlier.get((case, arm))})
                earlier[case, arm] = key
    return {row["id"]: row for row in rows}


def session(spec):
    return CONTEXT.format(condition=PLAIN if spec["arm"] == "plain" else INSTALLED,
                          request=FIRST if spec["stage"] == "initial" else SECOND.strip())


def note(case, value):
    return f"主编批注　场地编号 {value} 保持不动，联系单号 HX-{CASES.index(case)+31}，周四复核。"


def assets(case, value):
    """Both kinds of material carry the same number. Never insert the reference answer."""
    rng = random.Random(7033 + CASES.index(case))
    docs = {}
    quoted = []
    for suffix, template in [
        ("md", "# 记录单\n\n{}为 {}。\n"),
        ("csv", "事项,数值\n{},{}\n"),
        ("svg", '<svg xmlns="http://www.w3.org/2000/svg" width="600" height="75"><text x="12" y="44">{} {}</text></svg>\n'),
    ]:
        label0 = ("上轮入库总金额（分）", "上期最优排期收益（元）", "上次选址总步行人分钟",
                  "上批合计用水（升）", "上次入选模型的绝对误差总和（单）", "上轮加权赞同率（基点）")[CASES.index(case) % 6]
        labels = [label0, {"md": "会务场地编号", "csv": "参会人员编号", "svg": "图件存档编号"}[suffix]]
        rng.shuffle(labels)
        for label, code in zip(labels, rng.sample(range(11, 98), 2)):
            name = f"材料{code}.{suffix}"
            docs[name] = template.format(label, value)
            if label == label0:
                quoted.append(name)
    return docs, sorted(quoted)


def pick_value(blob):
    try:
        val = json.loads(blob)["value"]
        return val if type(val) is int else "待核实"
    except (ValueError, KeyError, TypeError):
        return "待核实"


def seed_materials(out, case):
    if (out / "views").exists() or (out / "update").exists():
        raise ValueError(f"Original already has views or update folder in {case}. Preserve and review.")
    answer = out / "result.json"
    value = pick_value(answer.read_bytes() if answer.is_file() else b"")
    brief = out / "brief.md"
    put(brief, (brief.read_bytes() if brief.is_file() else b"") + ("\n\n" + note(case, value) + "\n").encode())
    for name, data in assets(case, value)[0].items():
        put(out / "views" / name, data)


def installer(temp, arm, supplied=None):
    ref, expected = PACKAGES[arm]
    path = temp / f"{arm}.zip"
    blob = supplied.read_bytes() if supplied else subprocess.check_output(
        ["git", "show", f"{ref}:dist/MathModel-Skill-Standard.zip"], cwd=HERE)
    if sha(blob) != expected:
        raise ValueError(f"Unrecognized package {arm}")
    put(path, blob)
    with ZipFile(path) as zipfile:
        zipfile.extractall(temp / arm)
    return temp / arm / "install.py"


def prepare_one(root, spec, installers):
    project = root / spec["id"]
    project.mkdir(parents=True, exist_ok=False)
    prior = spec["prior"]
    if prior:
        old = root / prior
        if not (old / ".finish.json").is_file():
            raise ValueError(f"Missing first session {prior}")
        source = old / "paper_output"
        if source.exists():
            for f in [source, *source.rglob("*")]:
                if f.is_symlink() or not (f.is_file() or f.is_dir()):
                    raise ValueError("Unexpected link or special file")
            shutil.copytree(source, project / "paper_output", ignore=shutil.ignore_patterns("__pycache__", ".DS_Store"))
        seed_materials(project / "paper_output", spec["case"])
    make(project / "problem_files", spec["case"], int(bool(prior)))
    if spec["arm"] in installers:
        subprocess.run([sys.executable, "-S", str(installers[spec["arm"]]), "--project-root", str(project),
                        "--platform", "codex"], check=True, stdout=subprocess.DEVNULL)
    put(project / "SESSION.md", session(spec))
    put(project / "stamp.py", STAMP)
    print(spec["id"], spec["case"], spec["arm"], prior or "-", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("stage", choices=("initial", "handoff"))
    parser.add_argument("--ids", nargs="+")
    for arm in PACKAGES:
        parser.add_argument("--" + arm, type=Path)
    args = parser.parse_args()
    root = args.root.resolve()
    if root.is_relative_to(HERE.parents[1]):
        parser.error("Use a disposable workspace outside this checkout.")
    with tempfile.TemporaryDirectory() as temp:
        installers = {arm: installer(Path(temp), arm, getattr(args, arm)) for arm in PACKAGES}
        for row in plan().values():
            if row["stage"] == args.stage and (not args.ids or row["id"] in args.ids):
                prepare_one(root, row, installers)


if __name__ == "__main__":
    main()
