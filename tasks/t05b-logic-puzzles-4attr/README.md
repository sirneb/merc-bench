# Logic puzzles (4-attribute, minimal clues) (T5B)

6 zebra puzzles with minimized clue sets, no tools

## What it tests and why

Pure deduction with irreducible clue sets. Used for reliability replicates: same set, repeated attempts per config.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

Every configuration solves at least five of the six in every run, except Haiku 4.5@high, which ranges from 3 to 6.

- Fable 5@low, Fable 5.1@medium and Sonnet 5.5@low each missed one puzzle in one run.
- In the first round of the study Haiku 4.5@high looked like a clear collapse. Repeated runs show a wide spread instead.
