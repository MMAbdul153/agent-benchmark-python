#!/usr/bin/env python3
"""Code-quality metrics for a run folder's solution file, computed WITHOUT
third-party dependencies (radon, flake8, etc. are unavailable -- this
sandbox has no internet access to install them; confirmed via a blocked
proxy on `pip install radon`). Everything here is built on Python's own
standard library: `ast` for structure/complexity, `difflib` for diff-based
scope of change.

Metrics computed, per function in src/calculator.py:
  - cyclomatic complexity (McCabe): 1 + count of each decision point
    (if/elif, for, while, except, boolean and/or, ternary, comprehension
    if-clauses). This is the same definition radon uses, implemented
    directly against the AST rather than taken on faith from a library.
  - line count, parameter count, docstring presence.

Plus, diffed against the task's pristine template:
  - lines added / removed / changed (difflib.unified_diff-based).
  - which functions were touched vs. left alone (useful for checking a
    trial's own "X untouched" claims against the actual diff, not just
    trusting the notes in results.csv).

This does NOT compute a single "quality score" -- Progress Report 3's own
rubric (readability, maintainability, scope of change, regressions,
assertion quality) is qualitative by design; this script supplies the
objective numbers that rubric scoring should be checked against, not a
replacement for human judgment.

Usage:
    python scripts/code_quality_metrics.py --task T02 --condition agentic --run 1
"""
import argparse
import ast
import difflib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
CONFIG_PATH = REPO_ROOT / "scripts" / "tasks_config.json"


def run_dir_for(task, condition, run):
    name = f"{task}-{condition}" if run == 1 else f"{task}-{condition}-run{run}"
    return REPO_ROOT / "experimental_runs" / name


def load_config():
    with CONFIG_PATH.open() as f:
        return json.load(f)


class ComplexityVisitor(ast.NodeVisitor):
    """McCabe cyclomatic complexity: starts at 1, +1 per decision point."""

    def __init__(self):
        self.complexity = 1

    def visit_If(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_For(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_While(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_ExceptHandler(self, node):
        self.complexity += 1
        self.generic_visit(node)

    def visit_BoolOp(self, node):
        # `a and b and c` has 2 extra decision points (len(values) - 1)
        self.complexity += max(len(node.values) - 1, 0)
        self.generic_visit(node)

    def visit_IfExp(self, node):  # ternary
        self.complexity += 1
        self.generic_visit(node)

    def visit_comprehension(self, node):
        self.complexity += len(node.ifs)
        self.generic_visit(node)


def analyze_functions(source: str):
    tree = ast.parse(source)
    results = {}
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            visitor = ComplexityVisitor()
            visitor.visit(node)
            has_docstring = ast.get_docstring(node) is not None
            end_line = getattr(node, "end_lineno", node.lineno)
            results[node.name] = {
                "cyclomatic_complexity": visitor.complexity,
                "line_count": end_line - node.lineno + 1,
                "param_count": len(node.args.args),
                "has_docstring": has_docstring,
            }
    return results


def diff_summary(before_text: str, after_text: str):
    before_lines = before_text.splitlines(keepends=True)
    after_lines = after_text.splitlines(keepends=True)
    diff = list(difflib.unified_diff(before_lines, after_lines, lineterm=""))
    added = sum(1 for l in diff if l.startswith("+") and not l.startswith("+++"))
    removed = sum(1 for l in diff if l.startswith("-") and not l.startswith("---"))
    return {"lines_added": added, "lines_removed": removed, "diff_lines": diff}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--task", required=True)
    parser.add_argument("--condition", required=True, choices=["agentic", "nonagentic"])
    parser.add_argument("--run", type=int, default=1)
    parser.add_argument("--file", default="calculator.py",
                         help="Which file under src/ to analyze (default: calculator.py)")
    parser.add_argument("--show-diff", action="store_true",
                         help="Print the full unified diff against the pristine template")
    args = parser.parse_args()

    config = load_config()
    if args.task not in config:
        raise SystemExit(f"Unknown task '{args.task}'. Known: {list(config)}")

    run_dir = run_dir_for(args.task, args.condition, args.run)
    if not run_dir.exists():
        raise SystemExit(f"Run folder not found: {run_dir}")

    template_dir = REPO_ROOT / config[args.task]["template"]
    after_path = run_dir / "src" / args.file
    before_path = template_dir / "src" / args.file
    if not after_path.exists():
        raise SystemExit(f"{after_path} not found.")
    if not before_path.exists():
        raise SystemExit(f"{before_path} not found.")

    after_src = after_path.read_text()
    before_src = before_path.read_text()

    before_funcs = analyze_functions(before_src)
    after_funcs = analyze_functions(after_src)
    diff = diff_summary(before_src, after_src)

    print(f"=== Code-quality metrics: {args.task} {args.condition} run {args.run} ({args.file}) ===\n")
    print(f"Diff vs. pristine task_templates baseline: "
          f"+{diff['lines_added']} / -{diff['lines_removed']} lines\n")

    all_names = sorted(set(before_funcs) | set(after_funcs))
    for name in all_names:
        b = before_funcs.get(name)
        a = after_funcs.get(name)
        if b and a and b == a:
            print(f"  {name}: UNCHANGED  (complexity={a['cyclomatic_complexity']}, "
                  f"lines={a['line_count']}, params={a['param_count']}, "
                  f"docstring={a['has_docstring']})")
        elif b and a:
            print(f"  {name}: MODIFIED")
            print(f"      before: complexity={b['cyclomatic_complexity']}, lines={b['line_count']}, "
                  f"params={b['param_count']}, docstring={b['has_docstring']}")
            print(f"      after:  complexity={a['cyclomatic_complexity']}, lines={a['line_count']}, "
                  f"params={a['param_count']}, docstring={a['has_docstring']}")
        elif a and not b:
            print(f"  {name}: ADDED  (complexity={a['cyclomatic_complexity']}, "
                  f"lines={a['line_count']}, params={a['param_count']}, "
                  f"docstring={a['has_docstring']})")
        elif b and not a:
            print(f"  {name}: REMOVED (was: complexity={b['cyclomatic_complexity']}, lines={b['line_count']})")

    if args.show_diff:
        print(f"\n--- unified diff ({len(diff['diff_lines'])} lines) ---")
        for line in diff["diff_lines"]:
            print(line)
    else:
        print(f"\n(Run with --show-diff to print the full unified diff.)")


if __name__ == "__main__":
    main()
