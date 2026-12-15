"""Behavioral checks for scoped delivery, isolated replay and non-destructive handoff."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

import run_tests as workflow

SCRIPTS = workflow.ORCHESTRATOR_SCRIPTS
HANDOFF = SCRIPTS / "handoff.py"
GUARD = SCRIPTS / "workflow_guard.py"
PRE = SCRIPTS / "preflight_check.py"
ENTRY = "paper_output/code/team solver.py"
RESULT = "paper_output/numbers.json"
RUN = ("run", "--entry", ENTRY, "--result", RESULT)
BRIEF = "paper_output/会审.md"
SOLVER = """import json
from pathlib import Path
root = Path.cwd()
assert not Path('paper_output/会审.md').exists()
assert not Path('paper_output/numbers.json').exists()
cost = int(Path("problem_files/数量.txt").read_text(encoding='utf-8')) * 3
Path('paper_output/numbers.json').write_text(json.dumps({'基本': {'金额': cost, 'rate': 0.15},
    'schedule': ['B', 'D' if cost < 100 else 'A']}), encoding='utf-8')
Path('paper_output/指标.csv').write_text(f'cost\\n{cost}\\n', encoding='utf-8')
Path('paper_output/会审.md').write_text('do not overwrite', encoding='utf-8')
"""


class Delivery(unittest.TestCase):
    def setUp(self):
        suite = tempfile.TemporaryDirectory()
        self.addCleanup(suite.cleanup)
        self.root = Path(suite.name).resolve()
        self.out = self.root / "paper_output"
        self.meta = self.out / "handoff"
        self.raw = self.root / "problem_files"
        self.put("problem_files/数量.txt", "20")
        self.put(ENTRY, SOLVER)
        self.put(BRIEF, "按新口径成本 60<!--mm:/基本/金额--> 元。旧口径 60 元。比例 15%。\n")

    def put(self, name, data):
        path = self.root / name
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_bytes(data.encode())

    def read(self, name):
        return json.loads((self.root / name).read_text(encoding="utf-8"))

    def invoke(self, *args, code=0, script=HANDOFF):
        result = subprocess.run([sys.executable, str(script), *args], cwd=self.root, capture_output=True,
                                text=True, encoding="utf-8", errors="replace", timeout=45, check=False)
        self.assertEqual(result.returncode, code, result.stdout + result.stderr)
        self.assertNotIn("Traceback", result.stderr if script != HANDOFF else "")
        return result.stdout

    def status(self, *more):
        self.invoke("--status", *more, script=GUARD)
        return self.read(self.out / "qa/workflow_guard_report.json")

    def reviewed(self):
        return self.read(self.meta / "review.json")

    def test_quick_independent_of_full_gate_and_repeatable(self):
        self.invoke(*RUN)
        self.assertEqual(self.read(RESULT)["基本"]["金额"], 60)
        self.assertFalse((self.out / "input_manifest.json").exists())
        state = (self.meta / "baseline.json").read_bytes()
        self.invoke(*RUN)
        self.invoke("check")
        self.assertEqual(state, (self.meta / "baseline.json").read_bytes())
        self.assertFalse((self.meta / "review.json").exists())
        report = self.status()
        self.assertEqual((report["status"], report["steps"]), ("SCOPE_COMPLETE", []))
        self.assertEqual(report["acceptance_scope"], "QUICK_REPLAY_ONLY")
        self.assertEqual(self.status("--full")["next_step"], "S0")
        self.assertEqual(self.status()["delivery_scope"], "quick")
        self.invoke("--step", "S6", script=GUARD, code=1)
        self.invoke("--skill", "paper-formal-writer", script=GUARD, code=1)

    def test_replay_protects_working_files_and_tracks_real_delta(self):
        self.invoke(*RUN)
        self.put("problem_files/数量.txt", "50")
        body = (self.root / BRIEF).read_bytes() + "附注：60 户，160 人。人工更正 77<!--mm:/基本/金额-->。".encode()
        (self.root / BRIEF).write_bytes(body)
        self.put("paper_output/figures/report.svg", "old plot")
        self.put("paper_output/drafts/section.md", "60 元")
        self.put("paper_output/qa/rendered/final.pdf", "old render")
        self.put("paper_output/tables/cost.csv", "value\n60")
        self.invoke("check", code=1)
        early = self.reviewed()
        self.assertTrue(early["needs_recompute"])
        self.assertEqual(early["inputs"], {"problem_files/数量.txt": "modified"})
        self.assertFalse(early["values"])
        self.assertIn("60 → 150", self.invoke(*RUN, code=1))
        self.assertEqual(self.status()["status"], "REVIEW_REQUIRED")
        report = self.reviewed()
        self.assertEqual({row["role"] for row in report["impacted"].values()},
                         {"code", "figure", "table", "doc", "result"})
        self.assertEqual(report["impacted"][BRIEF]["edit"], "modified")
        self.assertEqual(report["impacted"][RESULT]["edit"], "unchanged")
        self.assertEqual({d["key"] for d in report["values"]}, {"/基本/金额", "/schedule/1"})
        self.assertEqual((self.root / BRIEF).read_bytes(), body)
        self.assertEqual(len(report["proposals"]), 1)
        self.assertEqual((self.root / report["proposals"][0]).read_bytes(), body.replace(b"60<!--", b"150<!--"))
        self.assertIn("paper_output/drafts/section.md", [h["path"] for h in report["hits"]])
        self.assertNotIn("160", [h["token"] for h in report["hits"]])
        self.assertEqual(self.read(RESULT)["基本"]["金额"], 60)
        candidate = self.root / report["candidate"]["directory"]
        self.assertEqual(self.read(candidate / RESULT)["基本"]["金额"], 150)
        self.invoke(*RUN, "--reviewed", "must not mask mismatched disk result", code=1)
        self.assertEqual(report["candidate"], self.reviewed()["candidate"])
        shutil.copyfile(candidate / RESULT, self.root / RESULT)
        shutil.copyfile(self.root / report["proposals"][0], self.root / BRIEF)
        self.invoke(*RUN, "--reviewed", "new prices and notes checked")
        self.invoke("check")
        self.assertEqual(self.reviewed()["status"], "CURRENT")
        self.assertEqual(len(list(self.meta.glob("history/*/review.json"))), 1)
        self.assertEqual(self.status()["status"], "SCOPE_COMPLETE")

    def test_attachment_sets_including_rename_and_restore(self):
        self.invoke(*RUN)
        item = self.raw / "数量.txt"
        new = item.with_name("改名.txt")
        item.rename(new)
        self.invoke("check", code=1)
        self.assertEqual(self.reviewed()["inputs"], {"problem_files/数量.txt": "removed", "problem_files/改名.txt": "added"})
        new.rename(item)
        self.invoke("check")
        self.assertEqual(self.reviewed()["status"], "CURRENT")

    def test_repeated_preflight_preserves_old_inputs_even_on_failure(self):
        self.put("problem_files/task.md", "Compute a total from the attached quantities.")
        self.put("problem_files/data.csv", "x,y\n2,0\n")
        self.invoke(script=PRE)
        initial = self.read(self.out / "input_manifest.json")
        old = {x["path"]: x["sha256"] for x in initial["entries"]}
        self.put("problem_files/data.csv", "x,y\n5,0\n")
        self.invoke(script=PRE)
        self.invoke(script=PRE)
        self.assertEqual(self.reviewed()["inputs"], {"problem_files/data.csv": "modified"})
        shutil.rmtree(self.raw)
        self.invoke(script=PRE, code=1)
        self.assertEqual(set(self.reviewed()["inputs"].values()), {"removed"})
        self.assertEqual(self.read(self.meta / "baseline.json")["raw"], old)
        self.assertTrue((self.root / BRIEF).exists())

    def test_older_project_run_preserves_previous_manifest_before_review(self):
        self.put("problem_files/task.md", "Compute a total from the attached quantities.")
        self.invoke(script=PRE)
        self.put(RESULT, '{"基本":{"金额":60}}')
        self.put("problem_files/数量.txt", "90")
        self.invoke(*RUN, code=1)
        self.assertEqual(self.reviewed()["inputs"], {"problem_files/数量.txt": "modified"})
        self.assertEqual(self.read(RESULT)["基本"]["金额"], 60)
        self.assertEqual(self.read(self.meta / "baseline.json")["kind"], "legacy")
        self.assertEqual(self.reviewed()["candidate"]["facts"]["/基本/金额"]["value"], 270)

    def test_changed_code_and_no_implicit_execution(self):
        self.invoke(*RUN)
        self.put(ENTRY, "from pathlib import Path\nPath('execution').touch()\nraise SystemExit(19)")
        self.invoke("check", code=1)
        self.assertTrue(self.reviewed()["needs_recompute"])
        self.status()
        self.assertFalse((self.root / "execution").exists())
        self.invoke(*RUN, code=2)
        self.assertIsNone(self.reviewed()["candidate"])
        self.assertEqual(self.read(RESULT)["基本"]["金额"], 60)

    def test_no_stale_candidate_after_changes_or_failed_run(self):
        self.invoke(*RUN)
        self.put("problem_files/数量.txt", "40")
        self.invoke(*RUN, code=1)
        self.assertTrue(self.reviewed()["candidate"])
        self.put("problem_files/数量.txt", "41")
        self.invoke("check", code=1)
        self.assertIsNone(self.reviewed()["candidate"])
        self.put("problem_files/数量.txt", "40")
        self.invoke(*RUN, "--also", "paper_output/missing.tsv", code=2)
        self.invoke("check", code=1)
        self.assertIsNone(self.reviewed()["candidate"])
        self.assertTrue(self.reviewed()["issues"])

    def test_edited_candidate_detected(self):
        self.invoke(*RUN)
        self.put("problem_files/数量.txt", "40")
        self.invoke(*RUN, code=1)
        candidate = self.root / self.reviewed()["candidate"]["directory"]
        self.put(candidate / RESULT, "{}")
        self.invoke("check", code=1)
        self.assertIsNone(self.reviewed()["candidate"])
        self.assertTrue(self.reviewed()["issues"])

    def test_existing_files_sidecars_and_malformed_results(self):
        self.put(RESULT, '{"manual":1}')
        self.invoke(*RUN, code=2)
        self.assertEqual(self.read(RESULT), {"manual": 1})
        self.assertFalse((self.meta/"baseline.json").exists())
        (self.root / RESULT).unlink()
        self.invoke(*RUN, "--also", "paper_output/指标.csv")
        self.assertTrue((self.out / "指标.csv").exists())
        self.invoke(*RUN, code=2)
        self.put("problem_files/数量.txt", "30")
        self.invoke(*RUN, "--also", "paper_output/指标.csv", code=1)
        self.assertEqual((self.out / "指标.csv").read_text(encoding="utf-8"), "cost\n60\n")
        self.assertIn("paper_output/指标.csv", self.reviewed()["candidate"]["outputs"])

    def test_invalid_answers_cannot_become_quick_evidence(self):
        for bad in ('{}', '{"x":NaN}', '{"x":1,"x":2}', '[]', '{"x": []}'):
            self.put(ENTRY, f"from pathlib import Path\nPath({RESULT!r}).write_text({bad!r})\n")
            self.invoke(*RUN, code=2)
            self.assertFalse((self.meta / "baseline.json").exists())

    def test_prevent_escape_symlinks_and_corrupt_receipts(self):
        for bad in ("paper_output/../else.json", "outside.json", "/abs.json", "paper_output/handoff/hi.json"):
            self.invoke(*RUN[:-1], bad, code=2)
        self.invoke(*RUN)
        self.put(self.meta / "baseline.json", '{"kind": "quick"}')
        self.invoke("check", code=2)
        self.invoke("--status", script=GUARD, code=1)

    def test_links_are_not_followed(self):
        target = self.root / "personal.md"
        target.write_text("unchanged", encoding="utf-8")
        try:
            (self.out / "external.md").symlink_to(target)
        except OSError:
            self.skipTest("No symlink support")
        self.invoke(*RUN, code=2)
        self.assertEqual(target.read_text(encoding="utf-8"), "unchanged")
        (self.out / "external.md").unlink()
        (self.raw / "other.md").symlink_to(target)
        self.invoke(*RUN, code=2)

    def test_altered_draft_only_does_not_force_new_calculation(self):
        self.invoke(*RUN)
        self.put(BRIEF, "reviewed by team")
        self.invoke("check", code=1)
        self.assertFalse(self.reviewed()["needs_recompute"])
        self.assertEqual(self.reviewed()["inputs"], {})
        self.assertNotIn(ENTRY, self.reviewed()["impacted"])

    def staged(self, step, scope):
        shutil.rmtree(self.raw)
        self.put("problem_files/problem.md", "Build a reproducible baseline model for question one.\n")
        self.put("problem_files/data.csv", "x,y\n1,2\n2,4\n3,6\n")
        self.invoke("--scope", scope, script=PRE)
        workflow.stage_workflow(self.out, step)

    def test_review_stop_and_explicit_expansion(self):
        self.staged("S1", "review")
        self.assertEqual(self.status()["acceptance_scope"], "REVIEW_ONLY")
        self.assertEqual(self.status("--full")["next_step"], "S2")
        self.invoke(script=PRE)
        self.assertEqual(self.status()["stop_after"], "S1")
        self.invoke("--scope", "analysis", script=PRE)
        self.assertEqual(self.status()["next_step"], "S2")
        self.invoke(script=workflow.UPDATE_WORKFLOW_MEMORY)
        memory = self.read(self.out / "context/workflow_memory.json")
        self.assertEqual(memory["workflow"]["stop_after"], "S6")
        self.assertFalse((self.out / "drafts").exists())

    def test_analysis_cannot_skip_evidence_or_enter_paper_by_accident(self):
        self.staged("S5", "analysis")
        self.assertEqual(self.status()["next_step"], "S6")
        self.assertFalse(self.meta.exists())
        self.invoke("--skill", "paper-formal-writer", script=GUARD, code=1)

    def test_analysis_index_source_links_and_metric_comparison(self):
        self.staged("S6", "analysis")
        report = self.status()
        self.assertEqual(report["status"], "SCOPE_COMPLETE")
        self.assertEqual(report["acceptance_scope"], "ANALYSIS_ONLY")
        self.assertEqual(self.status("--full")["next_step"], "S7")
        base = self.read(self.meta / "baseline.json")
        self.assertEqual(base["sources"][0]["inputs"][0]["rows_before"], 3)
        self.assertEqual(base["facts"]["/Q1~1score"]["value"], 1)
        self.put("problem_files/data.csv", "x,y\n1,9\n2,4\n3,6\n")
        self.invoke("--step", "S0", script=GUARD, code=1)
        self.invoke(script=PRE)
        self.assertEqual(self.reviewed()["direct_questions"], ["Q1"])
        self.assertIn("paper_output/tables/t1.csv", self.reviewed()["impacted"])
        self.assertEqual(self.status()["handoff_review"]["status"], "REVIEW_REQUIRED")
        metrics = self.out / "results/metrics.json"
        doc = self.read(metrics)
        doc["items"][0]["value"] = 2
        self.put(metrics, json.dumps(doc))
        self.invoke("check", code=1)
        self.assertEqual(self.reviewed()["values"][0]["after"]["value"], 2)
        self.invoke("record", "--reviewed", "reviewed project state")
        self.invoke("check")
        self.assertEqual(self.status()["status"], "INCOMPLETE")
        self.invoke("--step", "S6", script=GUARD, code=1)

    def test_explicit_paper_scope_cannot_accept_smoke_test(self):
        self.staged("S8", "competition")
        self.assertEqual(self.status()["next_step"], "S8")
        self.invoke("--step", "S8", script=GUARD, code=1)
        self.invoke("--scope", "short-report", script=PRE)
        self.assertEqual(self.status()["next_step"], "S8")
        self.assertFalse((self.meta / "baseline.json").exists())


if __name__ == "__main__":
    unittest.main(verbosity=2)
