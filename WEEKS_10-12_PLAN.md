# Weeks 10–12 Plan: Benchmarking Autonomous AI Coding Agents

Status as of 2026-11-10. This is the single runbook for finishing Weeks
10–12, tying every item back to Progress Report 3's own stated remaining
work (Sections 7–8). Everything referenced here that's marked **(built)**
already exists in `scripts/` and has passed its own test suite
(`scripts/test_bench_scripts.py`, 17/17 passing as of this writing).

---

## 0. What's already done (don't redo this)

| Script | Purpose | Status |
|---|---|---|
| `scripts/bench_reset.py` | Reset a run folder to pristine template | Built, tested |
| `scripts/bench_log.py` | Run tests, parse results, append verified row to `results.csv` | Built, tested, schema v2 (model_id/allowed_tools/tool_calls) |
| `scripts/migrate_results_schema.py` | One-time v1→v2 schema migration | Run already — `results.csv` is on v2, `results.csv.v1.bak` kept |
| `scripts/integrity_manifest.py` | SHA-256 before/after isolation check | Built, tested against real repo |
| `scripts/fault_detection_check.py` | Mutation-testing-style fault-detection check | Built, tested |
| `scripts/code_quality_metrics.py` | Cyclomatic complexity + diff-based scope of change (no external deps) | Built, tested |
| `scripts/test_bench_scripts.py` | Validation suite for all of the above | 17/17 passing |

T01–T03 each have one verified trial per condition (run 1) in `results.csv`.
**A real methodological finding came out of building `fault_detection_check.py`
just now**: the test suite for T01 does *not* catch an off-by-one mutation
in `apply_discount`'s bounds check (`> 100` → `>= 100` still passes all 12
tests). That's a genuine, demonstrated gap in that task's test coverage —
worth a sentence in the report, not something to quietly fix, since the
point of the benchmark is to measure what each condition's agent produces,
not to patch it afterward.

**Possible model-version drift, unverified**: the midterm screenshot (T01
agentic) appears to show "Claude Opus 5 Medium" in the VS Code status bar;
the Progress Report 3 screenshot (T02 agentic, Figure 2) appears to show
"Claude Opus 5.5 Medium." Zoom into both of your own screenshots to confirm
before citing this — I'm reading small UI text in embedded images, which
isn't as reliable as it reading as plain text. If confirmed, it's recorded
in `results.csv`'s new `model_id` column with that exact caveat already.

---

## 1. Week 10 (remaining): finish instrumenting every future trial

Nothing to build — just use what exists, going forward, for every trial
from here on:

```bash
# Example: logging a future agentic trial with full metadata
python scripts/bench_log.py --task T02 --condition agentic --run 2 \
    --system "Claude Code in VS Code" \
    --model-id "Claude Opus 5.5 Medium" \
    --allowed-tools "Read, Edit, Bash" \
    --tool-calls 3 \
    --start-ts 2026-11-11T10:00:00.000-05:00 \
    --end-ts   2026-11-11T10:00:09.000-05:00 \
    --notes "Fixed average() per TASK.md"
```

For non-agentic (ChatGPT) trials, leave `--model-id` blank unless the
product UI actually discloses a version string — don't guess one.

Also finish the two manual deliverables still open from Progress Report 3
itself:
- **Screenshots** — `evidence/screenshot-checklist-final.md` lists exactly
  which 11 to take; drop them into `images/` with the filenames given there
  and the report's `\ScreenshotPlaceholder` macros pick them up automatically
  on next compile.
- **Video demo** — `evidence/video-script-progress-report-3-SHORT.md` (~3 min).

---

## 2. Week 11: repeated trials + fault-detection + integrity, for real

The goal is N ≥ 3 trials per (task, condition) so T02/T03 stop being n=1,
matching what the report already flags as a limitation.

### 2.1 Per-trial runbook (repeat for run 2, 3, … of each task/condition)

```bash
# 1. Reset the run folder to pristine
python scripts/bench_reset.py --task T02 --condition agentic --run 2

# 2. Capture a BEFORE integrity manifest
python scripts/integrity_manifest.py capture --task T02 --condition agentic --run 2 --phase before

# 3. Run the trial itself:
#    - Agentic: open experimental_runs/T02-agentic-run2/ as its own VS Code
#      workspace folder, use evidence/t02-agentic-prompt.txt (edit the run
#      number references), record the agent's own start/end shell timestamps.
#    - Non-agentic: use evidence/t02-nonagentic-prompt.txt in a fresh ChatGPT
#      conversation, time it with an external stopwatch (submit → response
#      finished), paste the output back into experimental_runs/T02-agentic-run2/.

# 4. Capture an AFTER integrity manifest
python scripts/integrity_manifest.py capture --task T02 --condition agentic --run 2 --phase after

# 5. Compare — must show "No changes detected outside the active run folder"
python scripts/integrity_manifest.py compare --task T02 --condition agentic --run 2

# 6. Log the verified result
python scripts/bench_log.py --task T02 --condition agentic --run 2 \
    --system "Claude Code in VS Code" --model-id "..." --allowed-tools "..." \
    --tool-calls N --start-ts ... --end-ts ... --notes "..."

# 7. Fault-detection check on this trial's actual code
python scripts/fault_detection_check.py --task T02 --condition agentic --run 2

# 8. Code-quality metrics on this trial's actual code
python scripts/code_quality_metrics.py --task T02 --condition agentic --run 2
```

Do this for T01, T02, T03 × agentic/non-agentic, run 2 and run 3 at minimum
(6 task/condition pairs × 2 more runs = 12 more trials). Steps 2/4/5
(integrity) and 7/8 (fault-detection, quality) are optional-but-recommended
per run; at minimum run them once per task/condition so each has at least
one fully-instrumented trial, which is enough to report honestly as "spot
verification" even if you don't run them on every single repeat.

### 2.2 Aggregate into summary.csv

Once each task/condition has ≥2 runs, recompute aggregates (mean elapsed
time, consistency of completed/regressions across runs) and add T02/T03
rows to `summary.csv` alongside T01's existing ones — this directly
resolves the note currently in `summary.csv` explaining why they weren't
merged yet.

---

## 3. Week 12: quality rubric + final write-up

### 3.1 Apply the qualitative rubric

For each task/condition's final-run code, use `code_quality_metrics.py`'s
numbers (complexity, lines touched, functions modified vs. untouched) as
the *objective* evidence column next to a short qualitative judgment on:
readability, maintainability, scope of change (should match what the
trial's own notes claimed), regressions (cross-check against `results.csv`
directly, not memory), and assertion quality (for T03: do the added tests
actually assert meaningful things, or just that the function runs).

### 3.2 Write Progress Report 4 / final report sections

- Results table: all N trials per task/condition from the now-populated
  `results.csv`, with means and spread, not just single points.
- Methods: cite the integrity manifests and fault-detection results as
  the evidence for isolation and test-suite adequacy claims — point at
  `evidence/integrity/*.json` and the fault-detection output, don't just
  assert they were checked.
- Limitations: keep the existing n=1→n=N honesty framing, add the T01
  fault-detection miss as a disclosed, specific limitation of that task's
  test suite (not of the agent), and the model-version-drift caveat if you
  confirm it.

---

## 4. Full verification checklist before calling Weeks 10–12 "done"

- [ ] `python scripts/test_bench_scripts.py -v` → all tests pass (currently 17/17)
- [ ] `results.csv` has ≥2 runs logged for every task × condition
- [ ] Every logged run has a non-blank `model_id` where the system discloses
      one, and blank (not guessed) where it doesn't
- [ ] At least one integrity `compare` per task/condition shows `ok: true`
      with zero violations
- [ ] `fault_detection_check.py` has been run at least once per task and
      any MISSED result is written up, not silently dropped
- [ ] `code_quality_metrics.py` has been run on the final run of every
      task/condition and its numbers, not guesses, back the rubric scores
- [ ] `summary.csv` aggregates all three tasks, not just T01
- [ ] 11 screenshots in `images/`, report compiles with zero placeholder boxes
- [ ] Video recorded
- [ ] `git status` clean, everything committed and pushed
