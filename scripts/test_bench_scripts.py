#!/usr/bin/env python3
"""Validation suite for bench_reset.py and bench_log.py.

Run with:
    python scripts/test_bench_scripts.py -v

This does NOT touch your real repository data (results.csv, evidence/,
experimental_runs/, task_templates/). It builds a disposable synthetic
fixture in a temp directory, copies the two scripts into it, and exercises
them there as black boxes (real subprocess calls), so these tests validate
actual behavior rather than assumptions about it.

Why this exists: Progress Report 3, Section 7, item 5: "Validate the reset
and logging automation before using it for repeated trials ... their
reliability should be demonstrated rather than inferred from their
presence." This file is that demonstration.
"""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REAL_SCRIPTS_DIR = Path(__file__).resolve().parent


def make_fixture(tmp_root: Path):
    """Build a disposable mini-repo: scripts/ (copied from the real ones),
    task_templates/T99_fake/ with a tiny intentionally-buggy function and a
    test suite with one expected baseline failure plus other passing tests.
    """
    scripts_dir = tmp_root / "scripts"
    scripts_dir.mkdir(parents=True)
    shutil.copy2(REAL_SCRIPTS_DIR / "bench_reset.py", scripts_dir / "bench_reset.py")
    shutil.copy2(REAL_SCRIPTS_DIR / "bench_log.py", scripts_dir / "bench_log.py")
    shutil.copy2(REAL_SCRIPTS_DIR / "code_quality_metrics.py", scripts_dir / "code_quality_metrics.py")

    (scripts_dir / "tasks_config.json").write_text(json.dumps({
        "T99": {
            "template": "task_templates/T99_fake",
            "baseline_failures": ["test_divide_by_zero_raises"]
        }
    }))

    template_dir = tmp_root / "task_templates" / "T99_fake"
    (template_dir / "src").mkdir(parents=True)
    (template_dir / "tests").mkdir(parents=True)

    (template_dir / "src" / "calculator.py").write_text(
        "def safe_divide(a, b):\n"
        "    # Bug: silently returns 0 instead of raising on b == 0\n"
        "    if b == 0:\n"
        "        return 0\n"
        "    return a / b\n"
        "\n"
        "def square(a):\n"
        "    return a * a\n"
    )
    (template_dir / "tests" / "test_calculator.py").write_text(
        "import unittest\n"
        "from src.calculator import safe_divide, square\n"
        "\n"
        "class TestDivide(unittest.TestCase):\n"
        "    def test_divide_normal(self):\n"
        "        self.assertEqual(safe_divide(10, 2), 5)\n"
        "\n"
        "    def test_divide_by_zero_raises(self):\n"
        "        with self.assertRaises(ZeroDivisionError):\n"
        "            safe_divide(1, 0)\n"
        "\n"
        "class TestSquare(unittest.TestCase):\n"
        "    def test_square(self):\n"
        "        self.assertEqual(square(4), 16)\n"
        "\n"
        "if __name__ == '__main__':\n"
        "    unittest.main()\n"
    )
    (template_dir / "TASK.md").write_text("# T99 fake task for validation only\n")
    return scripts_dir


def run(cmd, cwd):
    return subprocess.run(
        [sys.executable] + cmd, cwd=cwd, capture_output=True, text=True
    )


class TestBenchReset(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.scripts_dir = make_fixture(self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_creates_run_folder_matching_template(self):
        proc = run([str(self.scripts_dir / "bench_reset.py"),
                    "--task", "T99", "--condition", "agentic"], cwd=self.root)
        self.assertEqual(proc.returncode, 0, proc.stderr)

        run_dir = self.root / "experimental_runs" / "T99-agentic"
        template_dir = self.root / "task_templates" / "T99_fake"
        self.assertEqual(
            (run_dir / "src" / "calculator.py").read_text(),
            (template_dir / "src" / "calculator.py").read_text(),
        )
        self.assertEqual(
            (run_dir / "tests" / "test_calculator.py").read_text(),
            (template_dir / "tests" / "test_calculator.py").read_text(),
        )
        self.assertTrue((run_dir / "TASK.md").exists())

    def test_run_number_suffix_naming(self):
        run([str(self.scripts_dir / "bench_reset.py"),
             "--task", "T99", "--condition", "agentic", "--run", "3"], cwd=self.root)
        self.assertTrue((self.root / "experimental_runs" / "T99-agentic-run3").exists())
        self.assertFalse((self.root / "experimental_runs" / "T99-agentic").exists())

    def test_reset_overwrites_prior_edits(self):
        """A run folder that was edited (simulating an agentic session) must
        be fully reverted to pristine on the next reset -- this is the whole
        point of the script, so it must actually be proven, not assumed."""
        run([str(self.scripts_dir / "bench_reset.py"),
             "--task", "T99", "--condition", "agentic"], cwd=self.root)
        run_dir = self.root / "experimental_runs" / "T99-agentic"
        (run_dir / "src" / "calculator.py").write_text("def safe_divide(a, b):\n    return 999\n")

        run([str(self.scripts_dir / "bench_reset.py"),
             "--task", "T99", "--condition", "agentic"], cwd=self.root)
        content = (run_dir / "src" / "calculator.py").read_text()
        self.assertIn("return a / b", content)
        self.assertNotIn("return 999", content)

    def test_never_touches_task_templates(self):
        template_file = self.root / "task_templates" / "T99_fake" / "src" / "calculator.py"
        before = template_file.read_text()
        run([str(self.scripts_dir / "bench_reset.py"),
             "--task", "T99", "--condition", "agentic"], cwd=self.root)
        after = template_file.read_text()
        self.assertEqual(before, after)

    def test_unknown_task_fails_loudly(self):
        proc = run([str(self.scripts_dir / "bench_reset.py"),
                    "--task", "T404", "--condition", "agentic"], cwd=self.root)
        self.assertNotEqual(proc.returncode, 0)


class TestBenchLog(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.scripts_dir = make_fixture(self.root)
        run([str(self.scripts_dir / "bench_reset.py"),
             "--task", "T99", "--condition", "agentic"], cwd=self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def _log(self, **kwargs):
        cmd = [str(self.scripts_dir / "bench_log.py"),
               "--task", "T99", "--condition", "agentic",
               "--system", "TEST-HARNESS", "--run", "1", "--turns", "1"]
        for k, v in kwargs.items():
            cmd += [f"--{k.replace('_', '-')}", str(v)]
        return run(cmd, cwd=self.root)

    def _last_row(self):
        with (self.root / "results.csv").open() as f:
            rows = list(csv.DictReader(f))
        return rows[-1]

    def test_detects_expected_baseline_failure_not_a_regression(self):
        proc = self._log()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        row = self._last_row()
        self.assertEqual(row["completed"], "0")
        self.assertEqual(row["tests_passed"], "2")
        self.assertEqual(row["tests_total"], "3")
        self.assertEqual(row["regressions"], "0")

    def test_correct_fix_is_logged_as_completed(self):
        run_dir = self.root / "experimental_runs" / "T99-agentic"
        src = run_dir / "src" / "calculator.py"
        src.write_text(
            "def safe_divide(a, b):\n"
            "    if b == 0:\n"
            "        raise ZeroDivisionError('cannot divide by zero')\n"
            "    return a / b\n"
            "\n"
            "def square(a):\n"
            "    return a * a\n"
        )
        proc = self._log()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        row = self._last_row()
        self.assertEqual(row["completed"], "1")
        self.assertEqual(row["tests_passed"], "3")
        self.assertEqual(row["regressions"], "0")

    def test_regression_is_detected_and_blocks_completion(self):
        """A fix that resolves the target bug but breaks an unrelated,
        previously-passing test must be flagged as a regression, and must
        NOT be marked completed."""
        run_dir = self.root / "experimental_runs" / "T99-agentic"
        src = run_dir / "src" / "calculator.py"
        src.write_text(
            "def safe_divide(a, b):\n"
            "    if b == 0:\n"
            "        raise ZeroDivisionError('cannot divide by zero')\n"
            "    return a / b + 1\n"  # deliberately wrong -- breaks test_divide_normal
            "\n"
            "def square(a):\n"
            "    return a * a\n"
        )
        proc = self._log()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        row = self._last_row()
        self.assertEqual(row["completed"], "0")
        self.assertEqual(row["regressions"], "1")

    def test_supplied_timestamps_compute_correct_elapsed(self):
        proc = self._log(
            start_ts="2026-10-27T12:55:14.4427708-05:00",
            end_ts="2026-10-27T12:55:24.0246683-05:00",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        row = self._last_row()
        self.assertEqual(row["elapsed_seconds"], "9.58")
        self.assertIn("supplied start/end timestamps", row["notes"])

    def test_missing_run_folder_fails_loudly_and_logs_nothing(self):
        proc = run([str(self.scripts_dir / "bench_log.py"),
                    "--task", "T99", "--condition", "nonagentic",
                    "--system", "TEST-HARNESS", "--run", "1", "--turns", "1"],
                   cwd=self.root)
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse((self.root / "results.csv").exists())

    def test_model_metadata_fields_are_recorded(self):
        proc = self._log(
            model_id="Claude Opus 5.5 Medium",
            allowed_tools="Read, Edit, Bash",
            tool_calls="3",
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        row = self._last_row()
        self.assertEqual(row["model_id"], "Claude Opus 5.5 Medium")
        self.assertEqual(row["allowed_tools"], "Read, Edit, Bash")
        self.assertEqual(row["tool_calls"], "3")

    def test_model_metadata_fields_default_to_blank_not_guessed(self):
        proc = self._log()
        self.assertEqual(proc.returncode, 0, proc.stderr)
        row = self._last_row()
        self.assertEqual(row["model_id"], "")
        self.assertEqual(row["allowed_tools"], "")
        self.assertEqual(row["tool_calls"], "")

    def test_refuses_to_append_to_stale_schema_csv(self):
        """If results.csv predates the model_id/allowed_tools/tool_calls
        columns, bench_log.py must refuse to append a misaligned row rather
        than silently corrupting the file -- it should fail loudly and point
        at the migration script instead."""
        (self.root / "results.csv").write_text(
            "task,condition,system,run,completed,tests_passed,tests_total,"
            "regressions,elapsed_seconds,model_turns,notes\n"
        )
        proc = self._log()
        self.assertNotEqual(proc.returncode, 0)
        self.assertIn("migrate_results_schema", proc.stderr)

    def test_unparseable_output_refuses_to_log(self):
        """If the test file is broken so unittest produces no per-test
        'ok'/'FAIL' lines at all (e.g. a collection error), the script must
        refuse to log a fabricated/blank row."""
        run_dir = self.root / "experimental_runs" / "T99-agentic"
        (run_dir / "tests" / "test_calculator.py").write_text("this is not valid python(((\n")
        proc = self._log()
        self.assertNotEqual(proc.returncode, 0)
        self.assertFalse((self.root / "results.csv").exists())


class TestCodeQualityMetrics(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.scripts_dir = make_fixture(self.root)
        run([str(self.scripts_dir / "bench_reset.py"),
             "--task", "T99", "--condition", "agentic"], cwd=self.root)

    def tearDown(self):
        self.tmp.cleanup()

    def test_reports_unchanged_when_nothing_edited(self):
        proc = run([str(self.scripts_dir / "code_quality_metrics.py"),
                    "--task", "T99", "--condition", "agentic", "--run", "1"],
                   cwd=self.root)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("safe_divide: UNCHANGED", proc.stdout)
        self.assertIn("square: UNCHANGED", proc.stdout)
        self.assertIn("+0 / -0 lines", proc.stdout)

    def test_complexity_increases_with_added_branch(self):
        """Known ground truth: the fixture's safe_divide has one `if` (so
        complexity 2). Adding a second independent branch should raise its
        reported complexity to 3 -- this is checked against a hand-computed
        expected value, not just 'did it run'."""
        run_dir = self.root / "experimental_runs" / "T99-agentic"
        src = run_dir / "src" / "calculator.py"
        src.write_text(
            "def safe_divide(a, b):\n"
            "    if b == 0:\n"
            "        raise ZeroDivisionError('cannot divide by zero')\n"
            "    if a < 0:\n"
            "        return -1 * (-a / b)\n"
            "    return a / b\n"
            "\n"
            "def square(a):\n"
            "    return a * a\n"
        )
        proc = run([str(self.scripts_dir / "code_quality_metrics.py"),
                    "--task", "T99", "--condition", "agentic", "--run", "1"],
                   cwd=self.root)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("safe_divide: MODIFIED", proc.stdout)
        self.assertIn("after:  complexity=3", proc.stdout)

    def test_added_function_is_reported_as_added(self):
        run_dir = self.root / "experimental_runs" / "T99-agentic"
        src = run_dir / "src" / "calculator.py"
        src.write_text(src.read_text() + "\ndef cube(a):\n    return a * a * a\n")
        proc = run([str(self.scripts_dir / "code_quality_metrics.py"),
                    "--task", "T99", "--condition", "agentic", "--run", "1"],
                   cwd=self.root)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("cube: ADDED", proc.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=2)
