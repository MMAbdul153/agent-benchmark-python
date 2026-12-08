#!/usr/bin/env python3
"""One-time migration: add model_id, allowed_tools, and tool_calls columns to
results.csv (Progress Report 3, Section 8, item 3: "Record the system
configuration, model identifier when available, allowed tools, conversational
turns, and tool calls consistently for every trial.")

Backs up the current file to results.csv.v1.bak before writing anything.

For the SIX rows that already exist (T01-T03, both conditions, run 1), the
new fields are backfilled from what was actually recorded in the report and
evidence files -- NOT invented. Where something was not captured at the time
(e.g., ChatGPT's exact model version, which the UI never discloses), the
field is left blank with an explicit note, per this project's own rule
against retrospectively claiming controls that were not recorded.

Usage:
    python scripts/migrate_results_schema.py
"""
import csv
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
RESULTS_CSV = REPO_ROOT / "results.csv"
BACKUP = REPO_ROOT / "results.csv.v1.bak"

NEW_HEADER = [
    "task", "condition", "system", "model_id", "allowed_tools", "run",
    "completed", "tests_passed", "tests_total", "regressions",
    "elapsed_seconds", "model_turns", "tool_calls", "notes",
]

# Best-effort backfill, keyed by (task, condition). Anything not listed here
# gets blank model_id/allowed_tools/tool_calls plus a "not recorded" note.
BACKFILL = {
    ("T01", "agentic"): {
        "model_id": "Claude Opus 5 Medium (read from VS Code status bar in "
                     "the midterm screenshot; not captured as structured "
                     "data at trial time -- verify against the original "
                     "screenshot before relying on this)",
        "allowed_tools": "Not recorded at trial time (pre-dates the explicit "
                          "SCOPE instruction used from T02 onward)",
        "tool_calls": "",
    },
    ("T01", "non-agentic"): {
        "model_id": "ChatGPT (exact model version not disclosed by the "
                     "product UI; not recorded)",
        "allowed_tools": "None (no file or tool access; prompt-only)",
        "tool_calls": "",
    },
    ("T02", "agentic"): {
        "model_id": "Claude Opus 5.5 Medium (read from VS Code status bar in "
                     "the Progress Report 3 screenshot; POSSIBLE VERSION "
                     "DRIFT from T01's \"Opus 5 Medium\" -- verify against "
                     "original screenshots)",
        "allowed_tools": "Read, Edit, Bash -- scoped by instruction to "
                          "experimental_runs/T02-agentic/ only (instruction, "
                          "not a sandboxed guarantee)",
        "tool_calls": "3",
    },
    ("T03", "agentic"): {
        "model_id": "Claude Opus 5.5 Medium (same caveat as T02 agentic)",
        "allowed_tools": "Read, Edit, Bash -- scoped by instruction to "
                          "experimental_runs/T03-agentic/ only (instruction, "
                          "not a sandboxed guarantee)",
        "tool_calls": "4",
    },
    ("T02", "non-agentic"): {
        "model_id": "ChatGPT (exact model version not disclosed by the "
                     "product UI; not recorded)",
        "allowed_tools": "None (no file or tool access; prompt-only)",
        "tool_calls": "",
    },
    ("T03", "non-agentic"): {
        "model_id": "ChatGPT (exact model version not disclosed by the "
                     "product UI; not recorded)",
        "allowed_tools": "None (no file or tool access; prompt-only)",
        "tool_calls": "",
    },
}


def main():
    if not RESULTS_CSV.exists():
        raise SystemExit(f"{RESULTS_CSV} not found.")

    with RESULTS_CSV.open(newline="") as f:
        reader = csv.DictReader(f)
        old_header = reader.fieldnames
        rows = list(reader)

    if old_header == NEW_HEADER:
        print("results.csv already uses the new schema. Nothing to do.")
        return

    expected_old_header = [
        "task", "condition", "system", "run", "completed", "tests_passed",
        "tests_total", "regressions", "elapsed_seconds", "model_turns", "notes",
    ]
    if old_header != expected_old_header:
        raise SystemExit(
            f"Unexpected existing header, refusing to guess how to migrate:\n"
            f"  found:    {old_header}\n"
            f"  expected: {expected_old_header}\n"
            f"Edit this script's expected_old_header if the schema changed "
            f"since this was written."
        )

    shutil.copy2(RESULTS_CSV, BACKUP)
    print(f"Backed up current results.csv to {BACKUP}")

    new_rows = []
    for row in rows:
        key = (row["task"], row["condition"])
        backfill = BACKFILL.get(key)
        new_row = dict(row)
        if backfill:
            new_row["model_id"] = backfill["model_id"]
            new_row["allowed_tools"] = backfill["allowed_tools"]
            new_row["tool_calls"] = backfill["tool_calls"]
        else:
            new_row["model_id"] = ""
            new_row["allowed_tools"] = ""
            new_row["tool_calls"] = ""
            new_row["notes"] = (
                row["notes"] + " [model_id/allowed_tools/tool_calls not "
                "recorded for this row; schema migrated after the fact.]"
            ).strip()
        new_rows.append(new_row)

    with RESULTS_CSV.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=NEW_HEADER)
        writer.writeheader()
        for row in new_rows:
            writer.writerow({k: row.get(k, "") for k in NEW_HEADER})

    print(f"Migrated {len(new_rows)} row(s) to the new schema in {RESULTS_CSV}")
    print("All backfilled fields are explicitly labeled as retrospective, "
          "not as if they were captured live during the trial.")


if __name__ == "__main__":
    main()
