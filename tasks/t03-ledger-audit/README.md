# Ledger audit (T3)

6 exact aggregates over 1,400 transaction rows, no tools

## What it tests and why

Precision aggregation at scale: balances, filtered counts, running-threshold detection, maxima, group sums, busiest-day counts. The strongest separator in the study.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

The wall battery — the dataset's lone hard separator, and the noisiest cell in the grid: Opus 4.8 spans 3-6/6 across replicates at every effort, Haiku 4.5 2-5/6, Haiku 5.5 3-6/6 (never clean; at max its thinking exhausts the 128k output cap in both replicates and it scores 0). Only Opus 5 (every effort), Opus 5.5 (medium up), Opus 5.6 (every effort), Sonnet 5.5 (high up), Sonnet 5.6 (medium up), Fable 5.1 (every effort), Fable 5.2 (every effort), Sonnet 5@max and Fable 5 (medium up) held 6/6 in both replicates; Opus 5.5@low dropped one (4-5/6), Sonnet 5.5 dropped one at low and one or two at medium, Sonnet 5.6@low dropped one in one replicate (5-6/6). Cheapest clean: Sonnet 5.6 @ medium at $0.33 a run, then Opus 5.6 @ low at $0.59. The biggest token grinds live here: Fable 5.2@max spent 128k-248k output tokens ($5.89-$11.51), once running past the output cap into a continuation turn, for the 6/6 it scores at low for $1.53.
