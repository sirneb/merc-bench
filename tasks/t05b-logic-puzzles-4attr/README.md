# Logic puzzles (4-attribute, minimal clues) (T5B)

6 zebra puzzles with minimized clue sets, no tools

## What it tests and why

Pure deduction with irreducible clue sets. Used for reliability replicates: same set, repeated attempts per config.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

Separates Haiku 4.5 from everyone: every other config, Haiku 5.5, Fable 5.2, Sonnet 5.6 and Opus 5.6 at every effort included, solved all 6 in both replicates (one Fable@low, one Fable 5.1@medium and one Sonnet 5.5@low sample: 5/6). Haiku@high spans 3-6/6 across samples — a wide variance band where the first generation of this study saw a crisp collapse.
