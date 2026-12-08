# Video script — Final Project (target: 3 minutes, ~400 words)

Read at a natural pace (~135 words/minute). Screen cues are in brackets.

---

## [0:00–0:20] Intro

"Hi, I'm Musa Abdulrafiu, with the final update for Senior Seminar One: a
controlled benchmark comparing an autonomous coding agent, Claude Code in VS
Code, against a conventional non-agentic workflow, ChatGPT browser chat, on
three small Python maintenance tasks."

*(Screen: repository homepage)*

## [0:20–1:00] What got built and why

"Every result here is verified by actually running the test suite, not
trusted from a model's own claim. Beyond the three tasks, I built tooling
to check the methodology itself: a validation suite for my own automation,
which found and fixed a real bug in how I was parsing test output; an
integrity check that hashes every file outside a trial's folder before and
after, to confirm nothing leaked scope; and a mutation-based fault-detection
check.

*(Screen: validation-suite-passing.png)*

That last one surfaced a genuine finding: T01's test suite passes all 12
tests cleanly, but it does not catch a specific off-by-one bug in the
discount bounds check. A passing suite isn't proof it would catch a real
defect — now I have a repeatable way to check that instead of assuming it."

*(Screen: fault-detection-t01.png)*

## [1:00–2:00] Results

"Every task-condition pair — T01, T02, T03, each in both the agentic and
non-agentic condition — now has three independent trials, eighteen in
total, all passing with zero regressions.

*(Screen: results-csv-final.png)*

Elapsed time varied by roughly a factor of two between runs of the same
condition, even under identical controls — which is itself the point: a
single trial isn't a stable estimate for either workflow, and three ties
were barely enough to show that.

One qualitative difference did hold up across trials: pasting generated
code out of a chat interface lost formatting — indentation, sometimes the
`__name__` guard — in six of seven non-agentic trials. Copying files
directly, as the agentic condition does, never had that problem. That's a
real, structural difference between the two workflows, independent of
either one's code quality."

*(Screen: code-quality-metrics.png)*

## [2:00–2:40] What this does and doesn't show

"This project does not find a basis to say one approach is categorically
better. Three tasks and three trials each is not enough for that kind of
claim, and I'm not making it. What it does deliver is a tested, reusable
methodology — isolated experimental controls, verified results, disclosed
corrections instead of silent ones — plus one concrete finding: passing
tests are not proof of fault detection."

*(Screen: integrity-compare.png)*

## [2:40–3:00] Close

"All three tasks, both conditions, three runs each, fully verified. Thanks
for watching."

---

**Word count: ~400 words → about 3 minutes at a natural pace.**
