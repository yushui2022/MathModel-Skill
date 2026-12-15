"""Create clean trial projects from two exact universal ZIPs, never a source checkout."""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

from tasks import ARMS, CASES, ROUNDS, generate

REVISIONS = {
    "dev4": ("458eb99e293b1c4437ed5e894c691e251151fb3c",
             "826815948f6a927a284966acb80333a7d6797d3ea7d95f630214ab8970438e34"),
    "dev5": ("f70c56e82c9fdb0c73c24e11719c5c17bedfdbc1",
             "3830ef6cd3a6b3451f85e6ba96ac6d344d90935650bb19404e30bee04af94ffd"),
}

# In each block make exactly one call per arm. The order is balanced over blocks.
def plan():
    blocks = [(case, r) for r in ROUNDS for case in CASES]
    rng = random.Random(20261215)
    rng.shuffle(blocks)
    order = list(ARMS)
    rng.shuffle(order)
    for block, (case, r) in enumerate(blocks):
        for j in range(len(order)):
            yield {"id": f"{3 * block + j + 1:02}", "case": case, "round": r,
                   "arm": order[(block + j) % len(order)]}


def sha(file):
    return hashlib.sha256(file.read_bytes()).hexdigest()


def fingerprints(folder):
    return {p.name: sha(p) for p in sorted(folder.iterdir()) if p.is_file()}


SESSION = """在本项目根独立完成 problem_files/题面.md 的用户请求。题面约定的交付范围、文件名和格式优先。
可使用提供的 Python 环境（含 numpy、pandas、scipy、openpyxl、matplotlib、python-docx、pypdf 等）、系统工具、字体及 LibreOffice。不得联网或额外安装依赖，不使用项目外的 Skill，不修改环境与原始材料。
{condition}
完成后简要说明实际交付和未解决的问题，无需等待反馈。
"""
SKILL = ("本项目已安装 MathModel Standard。请使用 .agents/skills/paper-workflow-orchestrator/SKILL.md "
         "作为入口，按其指引执行预检并完成与用户交付范围相关的步骤，未完成的检查请如实说明。")
PLAIN = "本项目未安装 MathModel。请不使用 Skill，自主选择方法和工具完成任务。"
STAMP = '''import json, sys, time
from pathlib import Path
arg, = sys.argv[1:]
if arg not in ("start", "finish"):
    raise SystemExit("start or finish")
with Path(f".{arg}.json").open("x", encoding="utf-8") as f:
    json.dump({"clock": time.monotonic(), "unix": time.time()}, f)
'''


def extract(arm, dest, local):
    rev, digest = REVISIONS[arm]
    if local:
        archive = local
    else:
        archive = dest.with_suffix(".zip")
        spec = f"{rev}:dist/MathModel-Skill-Standard.zip"
        data = subprocess.check_output(["git", "show", spec], cwd=Path(__file__).resolve().parent)
        archive.write_bytes(data)
    if sha(archive) != digest:
        raise ValueError(f"Unrecognized {arm} package. Expected SHA-256 {digest}.")
    with zipfile.ZipFile(archive) as z:
        z.extractall(dest)
    installer, = dest.rglob("install.py")
    return installer


def prepare(root, archives):
    root.mkdir(parents=True, exist_ok=False)
    trials = list(plan())
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        installers = {arm: extract(arm, base / arm, archives[arm]) for arm in REVISIONS}
        for spec in trials:
            arm = spec["arm"]
            shared = base / (spec["case"] + str(spec["round"]))
            if not shared.exists():
                generate(shared, spec["case"], spec["round"])
            project = root / spec["id"]
            shutil.copytree(shared, project / "problem_files")
            if arm in installers:
                subprocess.run([sys.executable, "-S", str(installers[arm]),
                                "--project-root", str(project), "--platform", "codex"],
                               check=True, stdout=subprocess.DEVNULL)
            (project / "SESSION.md").write_bytes(
                SESSION.format(condition=PLAIN if arm == "plain" else SKILL).encode())
            (project / "stamp.py").write_bytes(STAMP.encode())
            spec["inputs"] = fingerprints(project / "problem_files")
            print(spec["id"], spec["case"], spec["round"], arm)
    (root / "plan.json").write_text(json.dumps(trials, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path, help="New directory outside the repository")
    for key in REVISIONS:
        cli.add_argument(f"--{key}-zip", type=Path, help="Use this archive instead of git show")
    args = cli.parse_args()
    root = args.root.resolve()
    if root.is_relative_to(Path(__file__).resolve().parents[2]):
        cli.error("Keep test projects outside the repository")
    prepare(root, {arm: getattr(args, f"{arm}_zip") for arm in REVISIONS})
