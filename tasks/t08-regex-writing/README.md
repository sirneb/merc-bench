# Regex writing without testing (T8)

8 fullmatch patterns against trap sets, graded by execution

## What it tests and why

Write-only correctness: the model cannot test its patterns; the grader executes them against must-match / must-not-match sets.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

Nearly every run passes all eight. Four configurations missed one pattern in one run each.

- They are Haiku 4.5@medium, Haiku 4.5@high, Haiku 5.5@low and Fable 5.1@low.
- For the same result, the dearest configuration costs over 200 times as much as the cheapest and the slowest takes about 100 times as long as the fastest.
