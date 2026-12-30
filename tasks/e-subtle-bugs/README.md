# Subtle semantic bugs (E)

5 planted conceptual bugs in a search index

## What it tests and why

Novel semantic defects (document-frequency semantics, operator precedence, case asymmetry, phrase adjacency, normalization denominator) that resist pattern-matching review.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

Eight of the twelve models find all five bugs in every run at every effort. Only Haiku 4.5, Haiku 5.5, Sonnet 5 and Opus 4.8 ever miss one.

- Opus 4.8 finds 4/5 at low and high and all five only at xhigh, in both rounds of the study.
- Sonnet 5 finds 4/5 at low and medium and all five from high.
- Haiku 4.5 ranges from 3 to 5. Haiku 5.5 missed one bug in one run, at high.
