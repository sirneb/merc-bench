# Constraint gauntlet (T4)

one essay satisfying 10 mechanical constraints

## What it tests and why

Instruction-following under load: exact word counts, an e-free paragraph, exact substring counts, ordered first words, length caps -- all machine-checkable.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

No configuration except Haiku 4.5 ever loses more than one point.

- Never lost a point: Sonnet 5, Opus 4.8, Opus 5.6 and Fable 5.2.
- Fable 5 missed the same constraint (the word “cache” exactly five times) in both runs at low and in one run at medium and xhigh; its one miss at high was a different constraint. Fable 5.1 missed the “cache” count in one run at low, medium and high.
- Opus 5 and Sonnet 5.5 lost a point in both runs at low; Sonnet 5.5 did so once more at high.
- Lost a point in one run: Sonnet 5.6 at low, Opus 5.5 and Haiku 5.5 at medium and high.
- Correction: an early published result, Sonnet climbing from 3/10 to 10/10 with effort, was a grading error on answers wrapped in JSON.
