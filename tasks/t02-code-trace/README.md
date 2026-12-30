# Code trace (T2)

predict exact stdout of 8 Python snippets

## What it tests and why

Python semantics traps (mutable defaults, closure late binding, dict key collapse, try/finally returns, generator exhaustion). Ground truth produced by executing the snippets.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

Eight of the 56 configurations miss a snippet, almost always just one.

- Haiku 4.5 misses one at every effort, Sonnet 5 at low and medium (two in one run at low).
- Haiku 5.5@low, Opus 4.8@xhigh and Fable 5@high each missed one snippet in one run.
