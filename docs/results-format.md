# Run record format

One JSON file per run in `results/runs/`, named
`<task>_<family>_<effort>_<sample>.json` (lowercase task id). Any harness that
writes this format participates fully — runner, graders and report make no other
assumptions.

```json
{
  "task": "T3",                      // T1..T10, T5A, T5B, E  (see tasks/)
  "model": "claude-opus-5",          // exact model id as served
  "family": "opus5",                 // short grouping key; new models: pick any slug
  "effort": "medium",                // low|medium|high|xhigh|max|none
  "sample": "canonical",             // free tag; reruns of the same config get new tags
  "harness": "api",                  // api | claude-code | codex | cursor | ...
  "date": "2026-07-24",
  "answer": { ... },                 // the model's structured answer (see tasks/<dir>/schema.json)
  "usage": {                         // token counts, or null if unavailable
    "input": 123, "cache_write": 456, "cache_read": 789, "output": 1011
  },
  "duration_s": 42.5,                // wall-clock, or null
  "cost_usd": 0.1234,                // computed at your price basis, or null (the
                                     // aggregator recomputes it from `usage` for
                                     // known families, so a price fix re-prices all;
                                     // without `usage` it takes the CLI's own cost if
                                     // that day's complete records of the family
                                     // reproduce our prices, see docs/methodology.md)
                                     // a locally run model has no cost; see
                                     // HOSTED_PRICES in docs/adding-a-model.md
  "cost_basis": "standard list prices, USD/MTok",
  "cli": { ... },                    // claude-code only: per-attempt served models,
                                     // stop_reason, num_turns, thinking tokens and the
                                     // CLI's own total_cost_usd
  "cost_estimated": false,           // true when usage/cost is estimated or missing
  "notes": ""                        // condition deviations (e.g. "tools were available")
}
```

Rules of the road:

- **`answer` is sacred** — store exactly what the model produced (the structured
  object; if your harness only gives you text, store the raw text as a string and
  the graders will parse it tolerantly). Grading is always recomputed from it.
- **Effort `none`** is for models/harnesses without an effort control; don't fake one.
- **Never overwrite someone else's record** — pick a fresh `sample` tag. Multiple
  samples of the same config are aggregated as min–max ranges automatically.
- **Deviations go in `notes`**, not in silence: tool availability, retries,
  truncation, raised output limits.

- **`invalid: true`** marks a record whose answer failed validation (e.g. the
  response was truncated or unparseable even after the runner's retries), or —
  under `claude-code` — one whose tokens were produced by a model other than the
  one requested (Claude Code falls back to another model after a
  safety-classifier refusal; `cli.served_models` records what answered). The
  raw attempt is preserved for transparency, but graders and the report skip
  invalid records — a transport failure is not a model score. The shipped
  runner validates answers (JSON shape, required keys, and that any returned
  code compiles) and retries up to 3 times with a corrective note before
  marking a record invalid; retry token usage is included in `usage`. Two
  outcomes are *not* invalid but valid null answers (score 0): a run the harness
  cut off (output cap or one-hour wall clock), and a run whose every attempt
  came back complete from the requested model yet never contained the JSON (the
  model declined in prose). `notes` says which.
- New model families: add a display entry to `report/config.json` (name, color,
  price) — unknown families still render with defaults.
