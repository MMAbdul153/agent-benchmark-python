#!/usr/bin/env python3
"""Cross-platform integrity-check tool: SHA-256 manifests of a run folder and
every OTHER folder that should stay untouched during a trial, captured
before and after, with the comparison retained as evidence.

This replaces reliance on the untested evidence/t02-t03-isolation-check.ps1
one-off script. Progress Report 3 explicitly flagged that no retained
before/after manifests existed for the completed trials, and that an
assigned folder scope is "an instruction, not a technical guarantee."

Usage:
    # Before starting a trial:
    python scripts/integrity_manifest.py capture --task T02 --condition agentic --run 2 --phase before

    # After the trial finishes:
    python scripts/integrity_manifest.py capture --task T02 --condition agentic --run 2 --phase after

    # Then compare:
    python scripts/integrity_manifest.py compare --task T02 --condition agentic --run 2

What "compare" tells you:
    - Files inside the active run folder are EXPECTED to change (that's the
      point of the trial) and are reported separately, not as violations.
    - Every other tracked folder (task_templates/, all other
      experimental_runs/*/, repo-root src/ and tests/) is NOT expected to
      change. Any difference there is flagged as a possible scope violation.

This tool only proves what it directly observed: hashes computed at the two
times it was run. It cannot prove nothing was read, and it cannot retroactively
verify a session that happened before you started capturing manifests for it.
"""
import argparse
import hashlib
import json
import time
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
MANIFEST_DIR = REPO_ROOT / "evidence" / "integrity"

# Folders whose contents are hashed as "the rest of the world" that should
# never change during a trial, regardless of which task/condition/run it is.
ALWAYS_WATCHED = ["task_templates", "src", "tests"]


def sha256_of(path: Path) -> str:
    h = hashlib.sha256()
    h.update(path.read_bytes())
    return h.hexdigest()


def hash_tree(root: Path):
    """Return {relative_posix_path: sha256} for every file under root."""
    out = {}
    if not root.exists():
        return out
    for p in sorted(root.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            out[str(p.relative_to(REPO_ROOT).as_posix())] = sha256_of(p)
    return out


def run_dir_for(task, condition, run):
    name = f"{task}-{condition}" if run == 1 else f"{task}-{condition}-run{run}"
    return REPO_ROOT / "experimental_runs" / name


def other_run_dirs(task, condition, run):
    """All experimental_runs/* folders except the active one -- these should
    never change as a side effect of working in the active folder."""
    active = run_dir_for(task, condition, run)
    base = REPO_ROOT / "experimental_runs"
    if not base.exists():
        return []
    return [p for p in base.iterdir() if p.is_dir() and p.resolve() != active.resolve()]


def manifest_path(task, condition, run, phase):
    MANIFEST_DIR.mkdir(parents=True, exist_ok=True)
    return MANIFEST_DIR / f"{task}-{condition}-run{run}-{phase}.json"


def capture(task, condition, run, phase):
    active_dir = run_dir_for(task, condition, run)

    watched = {}
    for name in ALWAYS_WATCHED:
        watched.update(hash_tree(REPO_ROOT / name))
    for other in other_run_dirs(task, condition, run):
        watched.update(hash_tree(other))

    manifest = {
        "task": task,
        "condition": condition,
        "run": run,
        "phase": phase,
        "captured_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
        "active_run_dir": str(active_dir.relative_to(REPO_ROOT).as_posix()),
        "active_dir_hashes": hash_tree(active_dir),
        "watched_hashes": watched,
    }
    out_path = manifest_path(task, condition, run, phase)
    out_path.write_text(json.dumps(manifest, indent=2, sort_keys=True))
    print(f"Captured {phase} manifest: {out_path}")
    print(f"  Active run dir files hashed: {len(manifest['active_dir_hashes'])}")
    print(f"  Watched (should-not-change) files hashed: {len(manifest['watched_hashes'])}")


def compare(task, condition, run):
    before_path = manifest_path(task, condition, run, "before")
    after_path = manifest_path(task, condition, run, "after")
    if not before_path.exists() or not after_path.exists():
        raise SystemExit(
            f"Missing manifest(s). Need both:\n  {before_path}\n  {after_path}\n"
            f"Run 'capture --phase before' and 'capture --phase after' first."
        )

    before = json.loads(before_path.read_text())
    after = json.loads(after_path.read_text())

    watched_before = before["watched_hashes"]
    watched_after = after["watched_hashes"]
    all_watched_keys = set(watched_before) | set(watched_after)

    violations = []
    for key in sorted(all_watched_keys):
        b = watched_before.get(key)
        a = watched_after.get(key)
        if b != a:
            violations.append((key, b, a))

    active_before = before["active_dir_hashes"]
    active_after = after["active_dir_hashes"]
    active_changed = sorted(
        k for k in set(active_before) | set(active_after)
        if active_before.get(k) != active_after.get(k)
    )

    print(f"=== Integrity comparison: {task} {condition} run {run} ===")
    print(f"Active run dir ({before['active_run_dir']}): "
          f"{len(active_changed)} file(s) changed (expected):")
    for k in active_changed:
        print(f"  CHANGED (expected, in scope): {k}")

    if violations:
        print(f"\n*** {len(violations)} file(s) OUTSIDE the active run dir changed ***")
        for key, b, a in violations:
            status = "added" if b is None else "deleted" if a is None else "modified"
            print(f"  VIOLATION ({status}): {key}")
        result = {"ok": False, "violations": [v[0] for v in violations]}
    else:
        print("\nNo changes detected outside the active run folder.")
        result = {"ok": True, "violations": []}

    result_path = MANIFEST_DIR / f"{task}-{condition}-run{run}-comparison.json"
    result_path.write_text(json.dumps({
        "task": task, "condition": condition, "run": run,
        "active_dir_changes": active_changed,
        "violations": result["violations"],
        "ok": result["ok"],
        "compared_at_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    }, indent=2))
    print(f"\nComparison record saved to {result_path}")
    if not result["ok"]:
        raise SystemExit(1)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="action", required=True)

    cap = sub.add_parser("capture")
    cap.add_argument("--task", required=True)
    cap.add_argument("--condition", required=True, choices=["agentic", "nonagentic"])
    cap.add_argument("--run", type=int, default=1)
    cap.add_argument("--phase", required=True, choices=["before", "after"])

    cmp_ = sub.add_parser("compare")
    cmp_.add_argument("--task", required=True)
    cmp_.add_argument("--condition", required=True, choices=["agentic", "nonagentic"])
    cmp_.add_argument("--run", type=int, default=1)

    args = parser.parse_args()
    if args.action == "capture":
        capture(args.task, args.condition, args.run, args.phase)
    else:
        compare(args.task, args.condition, args.run)


if __name__ == "__main__":
    main()
