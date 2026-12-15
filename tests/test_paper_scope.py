"""Scope checks are separate from the small workflow/render smoke fixtures."""
import sys
import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import run_tests as workflow

sys.path.insert(0, str(workflow.PREPARE_AUTHORING.parent))
from paper_scope import (
    check_rendered_scope, checked_scope, delivery_scope, han_text_coverage, render_delivery_errors, scope_errors,
)
from build_paper_outline import build_outline
from prepare_authoring import build_sections, scoped_sections
from check_paper_format import citation_quality, competition_layout, strict_visual_qa_failures
from authoring_contracts import safe_relative_path, merge_requirements


class PaperScopeTests(unittest.TestCase):
    def plan(self, **kwargs):
        return {"delivery": delivery_scope(**kwargs), "question_ids": ["Q1", "Q2"]}

    def test_invalid_reason_or_plan_cannot_select_short_layout(self):
        for value in (None, [], {}, 1, "   "):
            with self.subTest(reason=value), self.assertRaises(ValueError):
                checked_scope({"delivery": {"mode": "short-report", "reason": value,
                                             "min_pages": 1, "min_body_chars": 100}})
        for value in (None, [], {"delivery": {"mode": []}}, {"delivery": {"mode": "short-report"}}):
            with self.subTest(plan=value), self.assertRaises(ValueError):
                checked_scope(value)

    def test_short_plan_retains_evidence_and_honors_custom_sections(self):
        outline = build_outline()
        outline["sections"][4]["subsections"] = [{
            "question_id": "Q1",
            "required_evidence": [{"name": "error", "metric_id": "mae", "value": 3}],
            "required_formulas": [{"formula_id": "mean"}],
            "required_tables": [{"table_id": "comparison"}],
            "required_figures": [{"figure_id": "plot"}],
        }]
        short = delivery_scope("short-report", "User wants a short memo", min_body_chars=300)
        full = build_sections(outline)
        for scope in (delivery_scope(), delivery_scope("smoke-test", "fixture")):
            self.assertEqual(scoped_sections(outline, scope), (full, outline["target_words"]))
        sections, targets = scoped_sections(outline, short)
        self.assertEqual([s["section_id"] for s in sections], ["report"])
        self.assertEqual(targets["ideal"], 300)
        self.assertEqual(sections[0]["requirements"], merge_requirements(full))
        self.assertTrue(all(sections[0]["requirements"].values()))
        outline["sections"][0]["title"] = "Reviewer's custom heading"
        self.assertEqual(scoped_sections(outline, short)[0], build_sections(outline))

    def test_numbered_references_and_competition_layout_stay_checked(self):
        text = "# 结论\n见文献 [1]。\n# 参考文献\n[1] 文献条目"
        self.assertEqual(citation_quality(text, short_report=True)[1], [])
        self.assertTrue(citation_quality(text)[1])
        self.assertTrue(citation_quality(text.replace("见文献 [1]", "见文献 [2]"), short_report=True)[1])
        self.assertTrue(citation_quality(text.replace("见文献 [1]", "说明"), short_report=True)[1])
        self.assertTrue(competition_layout(text, {"questions": [{"question_id": "Q1"}]})[1])

    def test_short_visual_qa_keeps_payload_headings_figures_and_tables(self):
        sample = {"exists": True, "nonspace_text_chars": 180, "paragraph_count": 6, "heading_count": 2}
        self.assertTrue(strict_visual_qa_failures(sample, 2, 160, 0, 0)[0])
        def errors(**extra):
            return strict_visual_qa_failures({**sample, **extra}, 2, 160, 0, 0, short_min_chars=150)[0]
        self.assertEqual(errors(), [])
        self.assertTrue(errors(nonspace_text_chars=50))
        self.assertTrue(errors(heading_count=0))
        self.assertTrue(strict_visual_qa_failures(sample, 2, 160, 1, 0, short_min_chars=150)[0])
        self.assertTrue(strict_visual_qa_failures(sample, 2, 160, 0, 1, short_min_chars=150)[0])
        self.assertTrue(errors(empty_table_count=1))

    def test_han_loss_is_detected_even_when_extractable_volume_looks_normal(self):
        source = "".join(chr(0x4e00 + i) for i in range(24))
        self.assertEqual(han_text_coverage(source * 10, source)[1], [])
        self.assertEqual(han_text_coverage(source, source[:12])[1], [])
        self.assertEqual(han_text_coverage(source[:19], "")[1], [])
        self.assertEqual(han_text_coverage("English text", "English text")[1], [])
        coverage, issues = han_text_coverage(source, "□" * 500 + source[:11] * 100)
        self.assertEqual(coverage, {"source_distinct": 24, "recovered_distinct": 11})
        self.assertTrue(issues)

    def test_short_report_real_authoring_requires_pdf_and_current_s7(self):
        # A generated outline normally implies a long competition paper.
        # An explicit scope should let a memo reach the actual render step.
        with tempfile.TemporaryDirectory() as tmp:
            cwd = Path(tmp).resolve()
            output = cwd / "paper_output"
            workflow.write_fresh_gate_report(output)
            workflow.write_json(output / "plan/paper_outline.json", build_outline())
            workflow.write_json(output / "figure_index.json", {"figures": []})
            workflow.write_json(output / "tables/table_index.json", {"tables": []})
            def invoke(script, *args, expect=0):
                res = workflow.run([sys.executable, str(script), *args], cwd)
                self.assertEqual(res.returncode, expect, res.stdout)
            invoke(workflow.PREPARE_AUTHORING, "--delivery", "short-report",
                   "--scope-reason", "Requested one-page memo", "--min-body-chars", "150")
            plan = workflow.load_json(output / "plan/writing_plan.json")
            self.assertEqual(plan["mode"], "global")
            self.assertEqual(plan["target_chars"]["ideal"], 150)
            source = (
                "# Field memo\n\n## Recommendation\n\nUse the pooled rate for a common population. "
                "Do not compare offices using a different share of priority orders at each location.\n\n"
                "## Limits\n\nThe dataset covers only one week. Check the decision again after the next cycle.\n"
            )
            draft = output / "drafts/global_draft.md"
            draft.write_text(source + "\nRetain both the split and pooled views in the interim draft.\n", encoding="utf-8")
            invoke(workflow.VALIDATE_AUTHORING, "--section", "GLOBAL")
            invoke(workflow.ASSEMBLE_SECTIONS)
            invoke(workflow.VALIDATE_AUTHORING, "--assembled")
            final = output / "final_paper_source.md"
            final.write_text(source, encoding="utf-8")
            invoke(workflow.VALIDATE_AUTHORING, "--final")
            invoke(workflow.FORMAT_DOCX)
            def audit():
                invoke(workflow.CHECK_PAPER_FORMAT, "--render", "skip", expect=1)
                return workflow.load_json(output / "format_check_report.json")
            report = audit()
            self.assertEqual(report["delivery_mode"], "short-report")
            self.assertEqual(report["acceptance_scope"], "NOT_ACCEPTED")
            self.assertEqual(len(report["failures"]), 1, report["failures"])
            self.assertIn("rendered PDF", report["failures"][0])
            self.assertNotIn("_main_text", report["docx_structure"])
            final.write_text(source + "\nA late edit invalidates approval.", encoding="utf-8")
            self.assertTrue(any("S7" in item for item in audit()["failures"]))

    def test_default_auto_does_not_accept_short_outline_as_competition(self):
        cwd, output = workflow.make_staged_scenario("scope_default", "S6")
        workflow.write_json(output / "plan/paper_outline.json", {
            "target_words": {"ideal": 300}, "questions": [{"question_id": "Q1"}],
        })
        result = workflow.run([sys.executable, str(workflow.PREPARE_AUTHORING), "--delivery", "competition"], cwd)
        self.assertEqual(result.returncode, 0, result.stdout)
        plan = workflow.load_json(output / "plan/writing_plan.json")
        self.assertEqual(plan["mode"], "section")
        self.assertGreaterEqual(plan["target_chars"]["ideal"], 14000)
        self.assertEqual(plan["delivery"]["min_body_chars"], 8000)

    def test_scope_exceptions_require_reason(self):
        for kwargs in ({"mode": "short-report"}, {"min_pages": 2}, {"min_body_chars": 100}):
            with self.assertRaises(ValueError):
                delivery_scope(**kwargs)
        self.assertEqual(delivery_scope("short-report", "User requested a short report")["min_pages"], 1)

    def test_small_declared_target_does_not_bypass_floor(self):
        plan = self.plan()
        plan["target_chars"] = {"ideal": 1}
        self.assertTrue(any("too short" in e for e in scope_errors("answer", plan)))

    def test_comments_code_appendix_cannot_pad_length(self):
        text = "# 5.1 Q1\nAnswer.\n<!--" + "hidden" * 2000 + "-->\n```python\n" + "code" * 2000 + "\n```\n# 附录\n" + "appendix" * 2000
        self.assertTrue(any("too short" in e for e in scope_errors(text, self.plan())))

    def test_hidden_question_heading_does_not_count(self):
        text = "<!--\n# 5.1 Q1\n-->\n" + "a" * 8100 + "\n# 5.2 Q2\n" + "b" * 400
        self.assertTrue(any("missing" in e and "Q1" in e for e in scope_errors(text, self.plan())))

    def test_each_question_needs_body(self):
        text = "# 5.1 Q1\n" + "a" * 8100 + "\n# 5.2 Q2\nshort"
        self.assertTrue(any("Q2" in e for e in scope_errors(text, self.plan())))
        self.assertEqual(scope_errors(text + "b" * 400, self.plan()), [])

    def test_real_pages_not_word_metadata(self):
        errors, _ = check_rendered_scope(["page"] * 5, self.plan())
        self.assertTrue(errors)
        self.assertEqual(check_rendered_scope(["page"] * 18, self.plan())[0], [])

    def test_appendix_pages_excluded(self):
        errors, counts = check_rendered_scope(["body"] * 5 + ["Appendix A"] + ["code"] * 20, self.plan())
        self.assertTrue(errors)
        self.assertEqual(counts["counted_main_pages"], 5)
        errors, counts = check_rendered_scope(["body"] * 5 + ["附录 A 补充算法"] + ["code"] * 20, self.plan())
        self.assertEqual(counts["counted_main_pages"], 5)
        self.assertTrue(errors)
        self.assertTrue(check_rendered_scope([""] * 18, self.plan())[0])

    def test_short_scope_remains_explicit(self):
        plan = self.plan(mode="smoke-test", reason="Synthetic fixture")
        self.assertEqual(check_rendered_scope(["body"], plan)[0], [])

    def test_skipped_render_does_not_finish_formal_delivery(self):
        self.assertTrue(render_delivery_errors(self.plan(), {"status": "SKIPPED"}))
        self.assertTrue(render_delivery_errors(self.plan(mode="short-report", reason="user request"), {"status": "UNAVAILABLE"}))
        self.assertEqual(render_delivery_errors(self.plan(mode="smoke-test", reason="fixture"), {"status": "SKIPPED"}), [])

    def test_workflow_guard_does_not_trust_skipped_render_pass(self):
        spec = importlib.util.spec_from_file_location("scope_guard", workflow.WORKFLOW_GUARD)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            out = root / "paper_output"
            plan = out / "plan/writing_plan.json"
            workflow.write_json(plan, self.plan())
            workflow.write_json(out / "format_check_report.json", {
                "delivery_mode": "competition", "acceptance_scope": "STANDARD_COMPETITION_CHECKS",
                "status": "PASS", "render_qa": {"status": "SKIPPED"},
                "input_hashes": {"paper_output/plan/writing_plan.json": workflow.sha256_file(plan)},
            })
            with patch.multiple(guard, BASE_DIR=root, OUTPUT_DIR=out):
                report = guard.check_s8()
            self.assertEqual(report["status"], "FAIL")
            self.assertTrue(any("rendered PDF" in f for f in report["failures"]), report)

    def test_workflow_guard_rechecks_rendered_pdf_hash(self):
        spec = importlib.util.spec_from_file_location("pdf_guard", workflow.WORKFLOW_GUARD)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            out = root / "paper_output"
            plan = out / "plan/writing_plan.json"
            workflow.write_json(plan, self.plan())
            pdf = out / "rendered.pdf"
            pdf.write_bytes(b"old test artifact")
            render = {"status": "PASS", "pdf": "paper_output/rendered.pdf", "pdf_sha256": workflow.sha256_file(pdf)}
            workflow.write_json(out / "format_check_report.json", {
                "delivery_mode": "competition", "acceptance_scope": "STANDARD_COMPETITION_CHECKS",
                "status": "PASS", "render_qa": render,
                "input_hashes": {"paper_output/plan/writing_plan.json": workflow.sha256_file(plan)},
            })
            pdf.write_bytes(b"tampered")
            with patch.multiple(guard, BASE_DIR=root, OUTPUT_DIR=out):
                report = guard.check_s8()
            self.assertTrue(any("PDF is missing or changed" in f for f in report["failures"]), report)

    def test_guard_reports_actual_scope_and_refuses_to_promote_short_report(self):
        spec = importlib.util.spec_from_file_location("label_guard", workflow.WORKFLOW_GUARD)
        guard = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(guard)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory).resolve()
            out = root / "paper_output"
            plan = out / "plan/writing_plan.json"
            workflow.write_json(plan, self.plan(mode="short-report", reason="User requested a memo"))
            pdf = out / "rendered.pdf"
            pdf.write_bytes(b"fixture for a hash check")
            report = {
                "status": "PASS", "delivery_mode": "short-report", "acceptance_scope": "SHORT_REPORT_ONLY",
                "render_qa": {"status": "PASS", "pdf": "paper_output/rendered.pdf",
                              "pdf_sha256": workflow.sha256_file(pdf)},
                "input_hashes": {"paper_output/plan/writing_plan.json": workflow.sha256_file(plan)},
            }
            path = out / "format_check_report.json"
            with patch.multiple(guard, BASE_DIR=root, OUTPUT_DIR=out):
                workflow.write_json(path, report)
                self.assertEqual(guard.check_s8()["acceptance_scope"], "SHORT_REPORT_ONLY")
                workflow.write_json(path, {**report, "acceptance_scope": "STANDARD_COMPETITION_CHECKS"})
                self.assertEqual(guard.check_s8()["status"], "FAIL")
                workflow.write_json(path, {**report, "input_hashes": {"paper_output/rendered.pdf": workflow.sha256_file(pdf)}})
                self.assertEqual(guard.check_s8()["acceptance_scope"], "NOT_ACCEPTED")

    def test_path_roots_and_drives(self):
        for value in ("C:escape.md", "C:/escape.md", "../escape.md", "/tmp/escape", "a\\..\\escape"):
            with self.assertRaises(ValueError):
                safe_relative_path(Path.cwd(), value)

    def test_platform_preflight_keeps_foreign_roots(self):
        text = (workflow.SKILLS / "paper-workflow-orchestrator/scripts/installation.py").read_text(encoding="utf-8")
        for root in ("skills", ".claude/skills", ".agents/skills", ".codex/skills", ".trae/skills"):
            self.assertIn(root, text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
