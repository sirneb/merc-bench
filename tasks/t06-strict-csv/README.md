# Strict CSV normalization (T6)

messy records to exact canonical CSV under 9 interacting rules

## What it tests and why

Attention-to-detail transform: date normalization, dedupe-by-latest, conditional quoting, multi-key sort, invalid-row filtering. Exact line-by-line grading.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

Only Haiku 4.5 drops lines, down to 7 of 13 in its worst run. Every other configuration is perfect.

- Haiku 4.5 scores 7-13 at low, 11-13 at medium and 12-13 at high.
- Haiku 5.5@low does the task perfectly for under a cent.
