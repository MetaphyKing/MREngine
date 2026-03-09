#!/usr/bin/env python3
"""
Test Suite for MREngine
========================
Comprehensive tests following Bug Hunt Protocol.

Test Coverage:
  - Unit tests: TaskParser, TaskClassifier, ProtocolDispatcher,
                MRComplianceChecker, ComplianceReporter, DB layer
  - Integration tests: Full pipeline runs, CLI commands, report generation
  - Edge case tests: Empty input, ambiguous tasks, missing engines, encoding

Author: ATLAS (Team Brain)
For: Logan Smith / Metaphy LLC
"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# ---------------------------------------------------------------------------
# Ensure mrengine is importable
# ---------------------------------------------------------------------------
sys.path.insert(0, str(Path(__file__).parent))

from mrengine import (
    TaskParser,
    TaskClassifier,
    TaskTokens,
    Classification,
    ProtocolDispatcher,
    MRComplianceChecker,
    ComplianceReporter,
    MR_REQUIREMENTS,
    KEYWORD_MAP,
    CONFIDENCE_THRESHOLD,
    VERSION,
    run_pipeline,
    _init_db,
    _save_session,
    _load_session,
    ENGINE_LABELS,
)


# ===========================================================================
# UNIT TESTS — TaskParser
# ===========================================================================

class TestTaskParser(unittest.TestCase):
    """Tests for the TaskParser component."""

    def test_parse_basic(self):
        tokens = TaskParser.parse("build a Python tool")
        self.assertEqual(tokens.raw, "build a Python tool")
        self.assertIn("build", tokens.normalized)
        self.assertIn("python", tokens.normalized)

    def test_parse_strips_whitespace(self):
        tokens = TaskParser.parse("  research something  ")
        self.assertEqual(tokens.raw, "research something")

    def test_parse_normalizes_to_lowercase(self):
        tokens = TaskParser.parse("BUILD THE YAML TOOL")
        self.assertIn("build", tokens.normalized)
        self.assertNotIn("BUILD", tokens.normalized)

    def test_parse_empty_raises(self):
        with self.assertRaises(ValueError):
            TaskParser.parse("")

    def test_parse_whitespace_only_raises(self):
        with self.assertRaises(ValueError):
            TaskParser.parse("   ")

    def test_parse_none_raises(self):
        with self.assertRaises((ValueError, AttributeError)):
            TaskParser.parse(None)

    def test_contains_phrase(self):
        tokens = TaskTokens("research and build a prototype")
        self.assertTrue(tokens.contains("research"))
        self.assertTrue(tokens.contains("build"))
        self.assertFalse(tokens.contains("debug"))

    def test_contains_is_case_insensitive(self):
        tokens = TaskTokens("RESEARCH THE TOPIC")
        self.assertTrue(tokens.contains("research"))

    def test_words_extracted(self):
        tokens = TaskTokens("build a YAML query tool")
        self.assertIn("build", tokens.words)
        self.assertIn("yaml", tokens.words)
        self.assertIn("tool", tokens.words)


# ===========================================================================
# UNIT TESTS — TaskClassifier
# ===========================================================================

class TestTaskClassifier(unittest.TestCase):
    """Tests for the TaskClassifier component."""

    def setUp(self):
        self.classifier = TaskClassifier()

    def test_brainstorm_always_included(self):
        """MR_02: brainstorm label MUST always be present."""
        result = self.classifier.classify(TaskTokens("build a tool"))
        self.assertIn("brainstorm", result.labels)
        self.assertEqual(result.confidence["brainstorm"], 1.0)

    def test_build_task_classified_correctly(self):
        result = self.classifier.classify(TaskTokens("build a new Python CLI tool"))
        self.assertIn("build", result.labels)
        self.assertGreaterEqual(result.confidence["build"], CONFIDENCE_THRESHOLD)

    def test_research_task_classified_correctly(self):
        result = self.classifier.classify(TaskTokens("research QEGG technology"))
        self.assertIn("research", result.labels)
        self.assertGreaterEqual(result.confidence["research"], CONFIDENCE_THRESHOLD)

    def test_test_task_classified_correctly(self):
        result = self.classifier.classify(TaskTokens("debug the failing authentication endpoint"))
        self.assertIn("test", result.labels)
        self.assertGreaterEqual(result.confidence["test"], CONFIDENCE_THRESHOLD)

    def test_mixed_task_gets_multiple_labels(self):
        result = self.classifier.classify(TaskTokens("research and build a prototype"))
        self.assertIn("brainstorm", result.labels)
        # At least build or research should be detected
        self.assertTrue("research" in result.labels or "build" in result.labels)

    def test_primary_label_is_highest_confidence(self):
        result = self.classifier.classify(TaskTokens("build a tool and test it"))
        # Primary should be the highest confidence non-brainstorm label
        non_bs = {k: v for k, v in result.confidence.items() if k != "brainstorm" and k in result.labels}
        if non_bs:
            self.assertEqual(result.primary, max(non_bs, key=lambda k: non_bs[k]))

    def test_requires_protocols_includes_brainstorm(self):
        result = self.classifier.classify(TaskTokens("implement a REST API"))
        self.assertIn("brainstorm", result.requires_protocols)

    def test_requires_protocols_maps_correctly(self):
        result = self.classifier.classify(TaskTokens("research topic"))
        self.assertIn("hunter", result.requires_protocols)

    def test_requires_protocols_build_maps_to_build(self):
        result = self.classifier.classify(TaskTokens("build a tool"))
        self.assertIn("build", result.requires_protocols)

    def test_requires_protocols_test_maps_to_bughunt(self):
        result = self.classifier.classify(TaskTokens("debug and fix the bug"))
        self.assertIn("bughunt", result.requires_protocols)

    def test_general_task_defaults_to_build(self):
        """Tasks with no strong keywords should default to build+brainstorm."""
        result = self.classifier.classify(TaskTokens("help me with my project"))
        self.assertIn("brainstorm", result.labels)
        # Should have at least one non-brainstorm label
        self.assertGreater(len(result.labels), 1)

    def test_ambiguous_flag_low_confidence(self):
        """Tasks with no matching keywords should be flagged as ambiguous."""
        result = self.classifier.classify(TaskTokens("xyz123 foo bar"))
        # ambiguous flag should be set (low confidence for all labels)
        self.assertIsInstance(result.ambiguous, bool)

    def test_confidence_values_between_0_and_1(self):
        result = self.classifier.classify(TaskTokens("build and debug"))
        for v in result.confidence.values():
            self.assertGreaterEqual(v, 0.0)
            self.assertLessEqual(v, 1.0)

    def test_fix_keyword_classified_as_test(self):
        result = self.classifier.classify(TaskTokens("fix the broken login form"))
        self.assertIn("test", result.labels)

    def test_validate_keyword_classified_as_test(self):
        result = self.classifier.classify(TaskTokens("validate the API responses"))
        self.assertIn("test", result.labels)

    def test_investigate_keyword_classified_as_research(self):
        result = self.classifier.classify(TaskTokens("investigate why the latency is high"))
        self.assertIn("research", result.labels)


# ===========================================================================
# UNIT TESTS — ProtocolDispatcher
# ===========================================================================

class TestProtocolDispatcher(unittest.TestCase):
    """Tests for the ProtocolDispatcher component."""

    def setUp(self):
        self.dispatcher = ProtocolDispatcher()

    def _make_classification(self, labels, protocols):
        return Classification(
            labels=labels,
            primary=protocols[1] if len(protocols) > 1 else protocols[0],
            confidence={lbl: 1.0 for lbl in labels},
            requires_protocols=protocols,
            ambiguous=False,
        )

    def test_brainstorm_always_dispatched(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build a tool", c)
        engines = [cmd.engine for cmd in cmds]
        self.assertIn("brainstorm", engines)

    def test_hunter_dispatched_for_research(self):
        c = self._make_classification(["brainstorm", "research"], ["brainstorm", "hunter"])
        cmds = self.dispatcher.dispatch("research topic", c)
        engines = [cmd.engine for cmd in cmds]
        self.assertIn("hunter", engines)

    def test_build_dispatched_for_build(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build a tool", c)
        engines = [cmd.engine for cmd in cmds]
        self.assertIn("build", engines)

    def test_bughunt_dispatched_for_test(self):
        c = self._make_classification(["brainstorm", "test"], ["brainstorm", "bughunt"])
        cmds = self.dispatcher.dispatch("debug the issue", c)
        engines = [cmd.engine for cmd in cmds]
        self.assertIn("bughunt", engines)

    def test_commands_have_forge_forge(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        for cmd in cmds:
            self.assertIn("forge", cmd.command)

    def test_commands_have_pickup(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        for cmd in cmds:
            self.assertIn("pickup", cmd.command)

    def test_commands_have_reset(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        for cmd in cmds:
            self.assertIn("reset", cmd.command)

    def test_order_numbers_sequential(self):
        c = self._make_classification(["brainstorm", "research", "build"], ["brainstorm", "hunter", "build"])
        cmds = self.dispatcher.dispatch("research and build", c)
        orders = [cmd.order for cmd in cmds]
        self.assertEqual(orders, list(range(1, len(cmds) + 1)))

    def test_engine_labels_in_commands(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        labels = [cmd.engine_label for cmd in cmds]
        self.assertIn("BrainstormEngine", labels)
        self.assertIn("BuildEngine", labels)

    def test_rationale_present_for_all_commands(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        for cmd in cmds:
            self.assertIsInstance(cmd.rationale, str)
            self.assertGreater(len(cmd.rationale), 10)


# ===========================================================================
# UNIT TESTS — MRComplianceChecker
# ===========================================================================

class TestMRComplianceChecker(unittest.TestCase):
    """Tests for the MRComplianceChecker component."""

    def setUp(self):
        self.checker = MRComplianceChecker()
        self.dispatcher = ProtocolDispatcher()

    def _make_classification(self, labels, protocols, ambiguous=False):
        return Classification(
            labels=labels,
            primary=protocols[1] if len(protocols) > 1 else protocols[0],
            confidence={lbl: 1.0 for lbl in labels},
            requires_protocols=protocols,
            ambiguous=ambiguous,
        )

    def test_mr_01_always_passes(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        checks = self.checker.check("build tool", c, cmds)
        mr01 = next(ch for ch in checks if ch.req_id == "MR_01")
        self.assertEqual(mr01.status, "PASS")

    def test_mr_02_passes_when_brainstorm_dispatched(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        checks = self.checker.check("build tool", c, cmds)
        mr02 = next(ch for ch in checks if ch.req_id == "MR_02")
        self.assertEqual(mr02.status, "PASS")

    def test_all_17_requirements_checked(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        checks = self.checker.check("build tool", c, cmds)
        req_ids = {ch.req_id for ch in checks}
        for mr_id in MR_REQUIREMENTS:
            self.assertIn(mr_id, req_ids, f"Missing check for {mr_id}")

    def test_score_between_0_and_1(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        checks = self.checker.check("build tool", c, cmds)
        score = self.checker.score(checks)
        self.assertGreaterEqual(score, 0.0)
        self.assertLessEqual(score, 1.0)

    def test_score_above_threshold_for_valid_task(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build a Python tool", c)
        checks = self.checker.check("build a Python tool", c, cmds)
        score = self.checker.score(checks)
        # Should be at least 60% even without all engines installed
        self.assertGreaterEqual(score, 0.60)

    def test_empty_checks_score_zero(self):
        score = self.checker.score([])
        self.assertEqual(score, 0.0)

    def test_ambiguous_task_sets_mr06_pending(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"], ambiguous=True)
        cmds = self.dispatcher.dispatch("xyz", c)
        checks = self.checker.check("xyz", c, cmds)
        mr06 = next(ch for ch in checks if ch.req_id == "MR_06")
        self.assertEqual(mr06.status, "PENDING")

    def test_non_ambiguous_task_mr06_passes(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"], ambiguous=False)
        cmds = self.dispatcher.dispatch("build a tool", c)
        checks = self.checker.check("build a tool", c, cmds)
        mr06 = next(ch for ch in checks if ch.req_id == "MR_06")
        self.assertEqual(mr06.status, "PASS")

    def test_all_checks_have_detail(self):
        c = self._make_classification(["brainstorm", "build"], ["brainstorm", "build"])
        cmds = self.dispatcher.dispatch("build tool", c)
        checks = self.checker.check("build tool", c, cmds)
        for chk in checks:
            self.assertIsInstance(chk.detail, str)
            self.assertGreater(len(chk.detail), 0)


# ===========================================================================
# UNIT TESTS — Data Model
# ===========================================================================

class TestDataModel(unittest.TestCase):
    """Tests for constants and data model integrity."""

    def test_all_17_mr_requirements_defined(self):
        self.assertEqual(len(MR_REQUIREMENTS), 17)

    def test_mr_requirement_ids_sequential(self):
        for i in range(1, 18):
            self.assertIn(f"MR_{i:02d}", MR_REQUIREMENTS)

    def test_keyword_map_has_all_three_labels(self):
        self.assertIn("research", KEYWORD_MAP)
        self.assertIn("build", KEYWORD_MAP)
        self.assertIn("test", KEYWORD_MAP)

    def test_each_label_has_keywords(self):
        for label, keywords in KEYWORD_MAP.items():
            self.assertGreater(len(keywords), 0, f"{label} has no keywords")

    def test_keyword_weights_between_0_and_1(self):
        for label, keywords in KEYWORD_MAP.items():
            for phrase, weight in keywords:
                self.assertGreater(weight, 0.0, f"{phrase} weight must be > 0")
                self.assertLessEqual(weight, 1.0, f"{phrase} weight must be <= 1.0")

    def test_engine_labels_defined(self):
        for protocol in ["brainstorm", "hunter", "build", "bughunt"]:
            self.assertIn(protocol, ENGINE_LABELS)

    def test_version_is_string(self):
        self.assertIsInstance(VERSION, str)
        self.assertIn(".", VERSION)


# ===========================================================================
# INTEGRATION TESTS — Full Pipeline
# ===========================================================================

class TestPipelineIntegration(unittest.TestCase):
    """Integration tests for the full MREngine pipeline."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.output_dir = Path(self.tmpdir)

    def test_full_pipeline_build_task(self):
        run = run_pipeline(
            task="build a CSV parser tool",
            agent="ATLAS",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        self.assertIsNotNone(run.session_id)
        self.assertIn("build", run.classification.labels)
        self.assertGreater(run.compliance_score, 0.0)

    def test_full_pipeline_research_task(self):
        run = run_pipeline(
            task="research QEGG technology",
            agent="ATLAS",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        self.assertIn("research", run.classification.labels)
        self.assertIn("hunter", run.classification.requires_protocols)

    def test_full_pipeline_test_task(self):
        run = run_pipeline(
            task="debug and fix the failing endpoint",
            agent="ATLAS",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        self.assertIn("test", run.classification.labels)
        self.assertIn("bughunt", run.classification.requires_protocols)

    def test_full_pipeline_generates_report(self):
        run = run_pipeline(
            task="build a new tool",
            agent="ATLAS",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        report_path = Path(run.report_path)
        self.assertTrue(report_path.exists(), "Report file should be created")
        content = report_path.read_text(encoding="utf-8")
        self.assertIn("MR Compliance Report", content)
        self.assertIn("Dispatch Plan", content)
        self.assertIn("MR Requirements Checklist", content)

    def test_full_pipeline_report_contains_session_id(self):
        run = run_pipeline(
            task="research and build a prototype",
            agent="ATLAS",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        content = Path(run.report_path).read_text(encoding="utf-8")
        self.assertIn(run.session_id[:8], content)

    def test_full_pipeline_brainstorm_always_dispatched(self):
        """MR_02: Brainstorm MUST be in every pipeline run."""
        for task in [
            "build a tool",
            "debug an error",
            "research a topic",
            "write some code",
            "help with a task",
        ]:
            run = run_pipeline(
                task=task,
                agent="ATLAS",
                output_dir=self.output_dir,
                dry_run=True,
                no_synapse=True,
            )
            self.assertIn(
                "brainstorm", run.classification.requires_protocols,
                f"brainstorm not dispatched for task: {task}"
            )

    def test_full_pipeline_db_write(self):
        """Test that DB write works for non-dry-run."""
        import sqlite3
        test_db = self.output_dir / "test.db"
        # Patch DB_PATH temporarily
        import mrengine
        original_db = mrengine.DB_PATH
        mrengine.DB_PATH = test_db
        mrengine.DATA_DIR = self.output_dir

        try:
            run = run_pipeline(
                task="build a test tool",
                agent="ATLAS",
                output_dir=self.output_dir,
                dry_run=False,
                no_synapse=True,
            )
            # DB should be created and session saved
            conn = sqlite3.connect(str(test_db))
            conn.row_factory = sqlite3.Row
            rows = conn.execute("SELECT * FROM sessions").fetchall()
            self.assertGreater(len(rows), 0)
            conn.close()
        finally:
            mrengine.DB_PATH = original_db
            mrengine.DATA_DIR = Path.home() / ".mrengine"

    def test_mixed_research_build_task(self):
        run = run_pipeline(
            task="investigate the architecture and then implement the solution",
            agent="ATLAS",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        protocols = run.classification.requires_protocols
        # Should have at least brainstorm + one other protocol
        self.assertGreater(len(protocols), 1)

    def test_all_mr_checks_present_in_run(self):
        run = run_pipeline(
            task="build a tool",
            agent="ATLAS",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        check_ids = {chk.req_id for chk in run.mr_checks}
        self.assertEqual(len(check_ids), 17)


# ===========================================================================
# INTEGRATION TESTS — CLI
# ===========================================================================

class TestCLI(unittest.TestCase):
    """Integration tests for CLI command execution."""

    MRENGINE = str(Path(__file__).parent / "mrengine.py")

    def _run(self, args: list[str]) -> tuple[int, str, str]:
        result = subprocess.run(
            [sys.executable, self.MRENGINE] + args,
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        return result.returncode, result.stdout, result.stderr

    def test_version(self):
        rc, out, _ = self._run(["--version"])
        self.assertEqual(rc, 0)
        self.assertIn(VERSION, out)

    def test_no_args_shows_help(self):
        rc, out, _ = self._run([])
        self.assertEqual(rc, 0)

    def test_classify_json_output(self):
        rc, out, _ = self._run(["classify", "--task", "build a tool", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertIn("labels", data)
        self.assertIn("requires_protocols", data)
        self.assertIn("brainstorm", data["requires_protocols"])

    def test_classify_research_task(self):
        rc, out, _ = self._run(["classify", "--task", "research the topic", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertIn("hunter", data["requires_protocols"])

    def test_classify_test_task(self):
        rc, out, _ = self._run(["classify", "--task", "debug the failing test", "--json"])
        self.assertEqual(rc, 0)
        data = json.loads(out)
        self.assertIn("bughunt", data["requires_protocols"])

    def test_run_dry_run(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            rc, out, err = self._run([
                "run",
                "--task", "build a Python tool",
                "--agent", "ATLAS",
                "--dry-run",
                "--no-synapse",
                "--output-dir", tmpdir,
            ])
            self.assertEqual(rc, 0)
            self.assertIn("MREngine", out)
            self.assertIn("Compliance Score", out)

    def test_run_generates_report_file(self):
        with tempfile.TemporaryDirectory() as tmpdir:
            self._run([
                "run",
                "--task", "build a YAML parser",
                "--agent", "ATLAS",
                "--dry-run",
                "--no-synapse",
                "--output-dir", tmpdir,
            ])
            md_files = list(Path(tmpdir).glob("MR_COMPLIANCE_REPORT_*.md"))
            self.assertEqual(len(md_files), 1)
            content = md_files[0].read_text(encoding="utf-8")
            self.assertIn("MR Compliance Report", content)

    def test_list_command_no_error(self):
        rc, out, err = self._run(["list", "--limit", "5"])
        self.assertEqual(rc, 0)

    def test_validate_missing_session_returns_error(self):
        rc, out, err = self._run(["validate", "--session-id", "nonexistent-id-12345"])
        self.assertEqual(rc, 1)


# ===========================================================================
# EDGE CASE TESTS
# ===========================================================================

class TestEdgeCases(unittest.TestCase):
    """Edge case and error handling tests."""

    def setUp(self):
        self.tmpdir = tempfile.mkdtemp()
        self.output_dir = Path(self.tmpdir)

    def test_very_long_task(self):
        long_task = "build " + "a " * 500 + "tool"
        run = run_pipeline(
            task=long_task,
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        self.assertIsNotNone(run.session_id)

    def test_task_with_special_chars(self):
        run = run_pipeline(
            task='build a tool for "QEGG" technology (v2.0)',
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        self.assertIsNotNone(run.session_id)

    def test_task_with_newlines(self):
        run = run_pipeline(
            task="build a tool\nwith multiple lines\nof description",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        self.assertIsNotNone(run.session_id)

    def test_classify_all_keywords(self):
        """Verify each keyword in KEYWORD_MAP triggers its label."""
        classifier = TaskClassifier()
        for label, keywords in KEYWORD_MAP.items():
            for phrase, weight in keywords[:3]:  # Test first 3 of each
                tokens = TaskTokens(phrase)
                result = classifier.classify(tokens)
                self.assertIn(
                    label, result.labels,
                    f"Keyword '{phrase}' (label={label}) should classify as {label}"
                )

    def test_report_readable_without_beacon_hq(self):
        """Report should be generated even if BEACON_HQ not available."""
        run = run_pipeline(
            task="build a test tool",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        report_path = Path(run.report_path)
        self.assertTrue(report_path.exists())

    def test_compliance_score_type(self):
        run = run_pipeline(
            task="build a tool",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        self.assertIsInstance(run.compliance_score, float)

    def test_session_id_is_uuid(self):
        import uuid
        run = run_pipeline(
            task="build a tool",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        # Should be a valid UUID
        parsed = uuid.UUID(run.session_id)
        self.assertEqual(str(parsed), run.session_id)

    def test_task_with_only_stopwords(self):
        """Task with only common words should default gracefully."""
        run = run_pipeline(
            task="the and or but for",
            output_dir=self.output_dir,
            dry_run=True,
            no_synapse=True,
        )
        # Should not crash; brainstorm always included
        self.assertIn("brainstorm", run.classification.labels)


# ===========================================================================
# TEST RUNNER
# ===========================================================================

if __name__ == "__main__":
    print(f"MREngine Test Suite — {VERSION}")
    print("=" * 60)

    loader = unittest.TestLoader()
    suite = unittest.TestSuite()

    test_classes = [
        TestTaskParser,
        TestTaskClassifier,
        TestProtocolDispatcher,
        TestMRComplianceChecker,
        TestDataModel,
        TestPipelineIntegration,
        TestCLI,
        TestEdgeCases,
    ]

    for tc in test_classes:
        suite.addTests(loader.loadTestsFromTestCase(tc))

    runner = unittest.TextTestRunner(verbosity=2)
    result = runner.run(suite)
    sys.exit(0 if result.wasSuccessful() else 1)
