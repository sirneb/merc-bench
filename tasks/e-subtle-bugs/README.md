# Subtle semantic bugs (E)

5 planted conceptual bugs in a search index

## What it tests and why

Novel semantic defects (document-frequency semantics, operator precedence, case asymmetry, phrase adjacency, normalization denominator) that resist pattern-matching review.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

The generation wall: Opus 4.8 stalls at 4/5 below xhigh in both study generations; Opus 5, Opus 5.5, Opus 5.6, Sonnet 5.5, Sonnet 5.6, Fable 5, Fable 5.1 and Fable 5.2 find 5/5 at every effort. Sonnet 5 crosses only at high; Haiku 4.5 is noisy (3-5/5); Haiku 5.5 finds 5/5 at every effort bar one 4/5 sample at high.
