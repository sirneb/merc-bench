# Ledger audit (T3)

6 exact aggregates over 1,400 transaction rows, no tools

## What it tests and why

Precision aggregation at scale: balances, filtered counts, running-threshold detection, maxima, group sums, busiest-day counts.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

The strongest separator among the ten original tasks. It is also noisy: Opus 4.8 scored 6/6 in one run and 3/6 in the next.

- Full marks in both runs at every effort: Opus 5, Opus 5.6, Fable 5.1 and Fable 5.2.
- From medium: Sonnet 5.6, Opus 5.5 and Fable 5. From high: Sonnet 5.5. Only at max: Sonnet 5.
- Never in both runs: Haiku 4.5, Haiku 5.5 and Opus 4.8. At max, Haiku 5.5 uses up the 128k output cap and scores 0.
- The top effort can be very expensive here: Fable 5.2@max cost $5.89 and $11.51 for the 6/6 it gets at low for $1.53.
