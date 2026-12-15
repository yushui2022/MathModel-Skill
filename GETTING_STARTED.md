# MathModel Skill Standard quick start

Use Standard when you need a modeling project with runnable code, traceable results and a checked Word/PDF handoff. For a single calculation, you can start by asking your Agent directly. See the [paired evaluation](benchmarks/skill_ab/README.md) for the tested scope and trade-offs. [中文安装说明](README.md#快速导入使用)

## 1. Install in a new contest project

Download the [universal ZIP](dist/MathModel-Skill-Standard.zip). Check it against [SHA256SUMS.txt](dist/SHA256SUMS.txt). Extract it **outside** your contest project. Create the project directory first. From the extracted directory, with Python 3.11 or 3.12 in your project environment, run these commands after replacing the example path.

```sh
python install.py --project-root "/path/to/project" --platform codex --check
python install.py --project-root "/path/to/project" --platform codex
python -m pip install -r requirements.txt
python -m pip check
```

Use one platform and one edition per project. The same ZIP supports all three hosts.

| Host | Flag | Project-local directory |
|---|---|---|
| Codex | `--platform codex` | `.agents/skills/` |
| Claude Code | `--platform claude` | `.claude/skills/` |
| Trae | `--platform trae` | `.trae/skills/` |

Refresh the Agent's skill discovery or reopen the project. Use `requirements-modeling.txt` for the optional SciPy solver. LibreOffice is needed for the final render check. See the [install guide](docs/agent-install-guide.md) for upgrades and recovery.

## 2. Check the inputs before writing

In the project root, put the statement and original attachments in `problem_files/`. For a first run, ask your Agent to stop after reviewing the inputs.

```text
Use paper-workflow-orchestrator in this project. Start with preflight and workflow
status. Read the statement and attachments, list the source sheet, fields, units
and outstanding questions for each subproblem, then stop before modeling.
```

Check the mapping against your originals. If discovery fails, point the Agent to `paper-workflow-orchestrator/SKILL.md` under the selected installation directory. Keep the working directory at the project root.

## 3. Continue to a checked paper

```text
Resume with paper-workflow-orchestrator from the first incomplete stage.
Run the code on the original files. Preserve the results, checks and figures.
Write the full paper to the contest rules, then verify the editable Word
document and rendered PDF. Tell me what remains if a check fails.
```

| What to inspect | Path under `paper_output/` |
|---|---|
| Input inventory | `input_manifest.json` |
| Analysis and run evidence | `code/`, `results/`, `qa/evidence_gate_report.json` |
| Source and editable paper | `final_paper_source.md`, `final_paper.docx` |
| PDF and render checks | `qa/rendered/final_paper.pdf`, `format_check_report.json` |

Review the actual conclusions and PDF pages yourself. For interrupted runs, see [resume and repair prompts](docs/starter-prompts.md).
