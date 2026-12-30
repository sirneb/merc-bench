# Knowledge recall (T7)

20 unambiguous technical facts, no tools or web

## What it tests and why

Parametric knowledge floor: chemistry symbols, ports, encodings, RFCs, Roman numerals. Hypothesis: bigger models know more.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

Every configuration answered all 20 questions in every run, so common technical knowledge does not separate the models.

- One grading correction (2026-10-08): item 12 ("SI prefix for 10^-9?") only accepted `nano`, and Haiku 5.5 answered with the symbol (`n` or `n (nano)`) in eight of its ten runs. The key now accepts the symbol. No other record changed.
