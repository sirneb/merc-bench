# State simulation (T10)

30 sequential warehouse-robot commands, exact final state

## What it tests and why

Sustained state tracking with conflict rules (walls, collisions, capacity, no-ops). Simulator-generated ground truth.

## Grading

`python grade.py <run-record.json>` prints `{task, score, total, detail}`. Ground truth is embedded in `grade.py`; it was generated/validated before any model ran (see docs/methodology.md).

## What we found

Every run of every configuration scored 7/7.

- Tracking state over 30 steps is solved. The long simulations (T13-T15) show where it stops being easy.
