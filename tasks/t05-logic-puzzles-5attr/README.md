# Logic puzzles (5-attribute) (T5A)

3 zebra puzzles, 25 cells each, solver-verified unique, no tools

## What it tests and why

Deduction with a bigger grid. Hypothesis: scale deepens the reasoning wall.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

Only three configurations ever missed a puzzle, in one run each: Haiku 4.5@low, Haiku 4.5@medium and Sonnet 5.5@high.

- The bigger grid did not make the puzzles harder. What makes a puzzle hard is having as few clues as possible, not its size (compare T5B).
