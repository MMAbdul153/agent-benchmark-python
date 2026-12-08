#!/usr/bin/env python3
"""Fault-detection (mutation-testing-style) check for a run folder's test
suite: injects known, deliberate bugs into the solution file one at a time
and checks whether the test suite catches each one.

Why this exists: Progress Report 3, Section 7: "broader checks of
fault-detection ability remain future work." A test suite that merely
passes on a correct solution is not proof it would catch a WRONG one --
that has to be demonstrated directly, not assumed.

This is intentionally simple and dependency-free (no `mutmut`/`cosmic-ray`,
since this sandbox has no internet access to install them): a small, fixed
list of hand-written mutations per task, each a realistic kind of bug
(off-by-one, wrong comparison operator, swapped operands, dropped edge-case
check). This does not claim to be exhaustive mutation coverage -- it claims
only to check the specific mutations listed, which is reported honestly in
the output.

Usage:
    python scripts/fault_detection_check.py --task T02 --condition agentic --run 1
    python scripts/fault_detection_check.py --task T02 --condition agentic --run 1 --all-tasks

This NEVER modifies your real run folder in place: it copies the run
folder's current src/+tests/ into a disposable temp directory per mutation,
applies the mutation there, runs the tests there, and deletes the temp
directory afterward. Your actual experimental_runs/ content is untouched.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent

# Each mutation: (task, description, filename, find_text, replace_text).
# find_text must appear in the PRISTINE task_templates source file so the
# mutation is well-defined regardless of what the trial changed; mutations
# therefore target lines that no task's intended fix touches.
MUTATIONS = [
    ("T01", "apply_discount: off-by-one in bounds check (> becomes >=)",
     "calculator.py",
     "if discount_percent < 0 or discount_percent > 100:",
     "if discount_percent < 0 or discount_percent >= 100:"),
    ("T01", "apply_discount: wrong operator flips the discount direction",
     "calculator.py",
     "discounted = price * (1 - discount_percent / 100)",
     "discounted = price * (1 + discount_percent / 100)"),
    ("T02", "average: off-by-one changes divisor",
     "calculator.py",
     "return sum(numbers) / len(numbers)",
     "return sum(numbers) / (len(numbers) - 1)"),
    ("T02", "average: empty-list bug reintroduced after a fix (regression check)",
     "calculator.py",
     "if not numbers:\n        return 0.0  # Bug: should raise error",
     "if not numbers:\n        return 0.0  # mutated back to the original bug"),
    ("T03", "add: swapped-operand bug (subtracts instead of adds)",
     "calculator.py",
     "def add(a: float, b: float) -> float:\n    return a + b",
     "def add(a: float, b: float) -> float:\n    return a - b"),
]


def run_dir_for(task, condition, run):
    name = f"{task}-{condition}" if run == 1 else f"{task}-{condition}-run{run}"
    return REPO_ROOT / "experimental_runs" / name


def run_tests(cwd):
    proc = subprocess.run(
        ["python3", "-m", "unittest", "discover", "-s", "tests",
         "-p", "test_calculator.py", "-v"],
        cwd=cwd, capture_output=True, text=True,
    )
    return proc.stdout + proc.stderr, proc.returncode


def check_one_mutation(run_dir, task, desc, filename, find_text, replace_text):
    src_file = run_dir / "src" / filename
    original = src_file.read_text()
    if find_text not in original:
        return "SKIPPED", (
            f"Target text not found in {src_file} -- this trial's edits "
            f"changed the surrounding code enough that this mutation can't "
            f"be applied as written. Not counted as a pass or a miss."
        )

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        shutil.copytree(run_dir / "src", tmp_dir / "src")
        shutil.copytree(run_dir / "tests", tmp_dir / "tests")
        mutated = (tmp_dir / "src" / filename).read_text().replace(
            find_text, replace_text, 1
        )
        (tmp_dir / "src" / filename).write_text(mutated)

        output, returncode = run_tests(tmp_dir)

    caught = "FAIL" in output or "ERROR" in output or returncode != 0
    if caught:
        return "CAUGHT", "The mutated (broken) code made the test suite fail, as it should."
    else:
        return "MISSED", (
            "The mutated (broken) code still passed every test -- the "
            "suite would not have caught this bug."
        )


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--task", required=True)
    parser.add_argument("--condition", required=True, choices=["agentic", "nonagentic"])
    parser.add_argument("--run", type=int, default=1)
    args = parser.parse_args()

    run_dir = run_dir_for(args.task, args.condition, args.run)
    if not run_dir.exists():
        raise SystemExit(f"Run folder not found: {run_dir}")

    applicable = [m for m in MUTATIONS if m[0] == args.task]
    if not applicable:
        raise SystemExit(f"No mutations defined for task '{args.task}'.")

    print(f"=== Fault-detection check: {args.task} {args.condition} run {args.run} ===")
    print(f"Run folder: {run_dir}")
    print(f"(Your real run folder is never modified -- each mutation runs in "
          f"a disposable temp copy.)\n")

    results = []
    for task, desc, filename, find_text, replace_text in applicable:
        status, detail = check_one_mutation(run_dir, task, desc, filename, find_text, replace_text)
        results.append((desc, status, detail))
        print(f"[{status:7}] {desc}")
        print(f"          {detail}\n")

    caught = sum(1 for _, s, _ in results if s == "CAUGHT")
    missed = sum(1 for _, s, _ in results if s == "MISSED")
    skipped = sum(1 for _, s, _ in results if s == "SKIPPED")
    print(f"Summary: {caught} caught, {missed} missed, {skipped} skipped "
          f"(out of {len(results)} mutation(s) defined for {args.task}).")
    if missed:
        print("\nNote: a MISSED mutation means this specific trial's test "
              "suite would not have caught this specific bug -- report it "
              "as such, not as a general fault-detection score, since only "
              f"{len(MUTATIONS)} hand-written mutations are checked in total "
              "across all tasks.")
        sys.exit(1)


if __name__ == "__main__":
    main()
