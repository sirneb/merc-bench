#!/usr/bin/env python3
"""Run MERC tasks through OpenCode headless and write run records.

This is a Path-3 harness (docs/adding-a-model.md): runner/run.py only knows
the Anthropic API and Claude Code, so OpenCode gets its own adapter. Each task
is one fresh, archived, standalone `opencode run` with a tool-free `bench`
agent (every permission denied) in a clean temporary directory, so repo
instructions, skills, and the interactive session's context cannot leak in.

Examples:
  # All 15 tasks at low effort for the current local model:
  python runner/run_opencode.py --tasks all --sample oc1

  # One task, or a different effort (mapped to an OpenCode #variant):
  python runner/run_opencode.py --tasks T13 --effort high --sample oc2

Records land in results/runs/ (see docs/results-format.md) and are graded by
`make report`, exactly like records from the other harnesses. One shot per
record: no retries are folded into a record -- a rerun is a new --sample.
Transport failures (nonzero exit, timeout) are written as `invalid: true`
records so the aggregator skips them; unparsable or truncated answers are
valid records (the graders parse text tolerantly / score null as 0).
"""
import argparse
import json
import os
import subprocess
import sys
import tempfile
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from run import TASK_DIR, load_task, extract_json, validate_answer  # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

BENCH_CONFIG = {
    "$schema": "https://opencode.ai/config.json",
    "agents": {
        "bench": {
            "mode": "primary",
            "description": "Tool-free benchmark agent",
            "system": ("You are a benchmark respondent. Use no tools. "
                       "Respond with only the requested JSON object."),
            "permissions": [{"action": "*", "resource": "*", "effect": "deny"}],
        }
    },
}


def parse_events(stdout):
    """Collect text and summed token/cost totals from --format json NDJSON."""
    texts, finishes, sessions = [], [], set()
    for line in stdout.splitlines():
        try:
            ev = json.loads(line)
        except Exception:
            continue
        if ev.get("sessionID"):
            sessions.add(ev["sessionID"])
        if ev.get("type") == "text":
            texts.append(ev.get("part", {}).get("text", ""))
        elif ev.get("type") == "step_finish":
            finishes.append(ev.get("part", {}))
    usage, cost = None, None
    if finishes:
        usage = {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0}
        for fin in finishes:
            tok = fin.get("tokens") or {}
            usage["input"] += tok.get("input", 0) or 0
            usage["cache_write"] += (tok.get("cache") or {}).get("write", 0) or 0
            usage["cache_read"] += (tok.get("cache") or {}).get("read", 0) or 0
            usage["output"] += tok.get("output", 0) or 0
        costs = [fin.get("cost") for fin in finishes if fin.get("cost") is not None]
        cost = round(sum(costs), 4) if costs else None
    return "".join(texts), usage, cost, finishes, sorted(sessions)


def run_task(tid, model, effort, family, sample, outdir, timeout, overwrite):
    prompt, schema = load_task(tid)
    full = (prompt + "\n\nRespond with ONLY a single JSON object matching "
            "this JSON Schema (no prose, no code fences):\n" + json.dumps(schema))
    selector = model if effort == "none" else f"{model}#{effort}"
    fname = f"{tid.lower()}_{family}_{effort}_{sample}.json"
    path = os.path.join(outdir, fname)
    if os.path.exists(path) and not overwrite:
        print(f"[{tid}] exists, skipping {fname} (use a new --sample or --overwrite)",
              flush=True)
        return True

    with tempfile.TemporaryDirectory(prefix="merc-opencode-") as workdir:
        os.makedirs(os.path.join(workdir, ".opencode"), exist_ok=True)
        with open(os.path.join(workdir, "opencode.jsonc"), "w") as f:
            json.dump(BENCH_CONFIG, f, indent=2)
        t0 = time.time()
        try:
            r = subprocess.run(
                ["opencode", "run", "--standalone", "--archived", "--agent", "bench",
                 "--model", selector, "--format", "json", full],
                cwd=workdir, capture_output=True, text=True, timeout=timeout)
            dur = round(time.time() - t0, 1)
            transport_error = None
        except subprocess.TimeoutExpired:
            dur = round(time.time() - t0, 1)
            r, transport_error = None, f"opencode run timed out after {dur:.0f}s"

    notes, invalid = [], False
    if transport_error:
        raw, usage, cost, finishes, sessions = "", None, None, [], []
        answer = None
        notes.append(transport_error)
        invalid = True
    elif r.returncode != 0:
        raw, usage, cost, finishes, sessions = "", None, None, [], []
        answer = None
        notes.append(f"opencode run exit {r.returncode}: "
                     f"{(r.stderr or r.stdout).strip()[-200:]}")
        invalid = True
    else:
        raw, usage, cost, finishes, sessions = parse_events(r.stdout)
        answer = extract_json(raw) if raw else None
        if answer is None and raw:
            answer = raw  # graders parse text tolerantly; keep it verbatim
        reason = []
        if not validate_answer(answer, schema, reason):
            notes.append("answer failed validation: " + "; ".join(reason))
        bad_reasons = sorted({f.get("reason") for f in finishes
                              if f.get("reason") not in (None, "stop")})
        if bad_reasons:
            notes.append(f"finish_reason(s): {', '.join(bad_reasons)}")

    rec = {
        "task": tid, "model": model, "family": family, "effort": effort,
        "sample": sample, "harness": "opencode", "date": time.strftime("%Y-%m-%d"),
        "answer": answer, "usage": usage, "duration_s": dur,
        "cost_usd": cost, "cost_basis": "opencode step_finish cost (harness-reported)",
        "cost_estimated": cost is None,
        "opencode": {"selector": selector, "session_ids": sessions,
                     "finish_reasons": [f.get("reason") for f in finishes]},
        "notes": "; ".join(notes),
    }
    if invalid:
        rec["invalid"] = True
    os.makedirs(outdir, exist_ok=True)
    with open(path, "w") as f:
        json.dump(rec, f, indent=1)
    grade = subprocess.run(
        [sys.executable, os.path.join(ROOT, "tasks", TASK_DIR[tid], "grade.py"), path],
        capture_output=True, text=True)
    print(f"[{tid}] saved {fname} · {dur}s · grade: "
          f"{grade.stdout.strip()[:120] or grade.stderr.strip()[-120:]}", flush=True)
    return not invalid


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", default="local/muse-glimmer-1.5-30b",
                    help="OpenCode selector, provider/model (variant added from --effort)")
    ap.add_argument("--family", default="glimmer15",
                    help="short grouping key used for the record filename")
    ap.add_argument("--effort", default="low",
                    help="low|medium|high|xhigh|max|none (sent as a #variant)")
    ap.add_argument("--tasks", default="all", help="all or comma list, e.g. T1,T13")
    ap.add_argument("--sample", default="oc1", help="free-form sample tag")
    ap.add_argument("--outdir", default=os.path.join(ROOT, "results", "runs"))
    ap.add_argument("--timeout", type=int, default=1800,
                    help="per-task wall-clock cap in seconds")
    ap.add_argument("--overwrite", action="store_true",
                    help="overwrite existing records for this sample (default: skip)")
    args = ap.parse_args()

    tids = list(TASK_DIR) if args.tasks == "all" else \
        [t.strip().upper() for t in args.tasks.split(",") if t.strip()]
    unknown = [t for t in tids if t not in TASK_DIR]
    if unknown:
        ap.error(f"unknown task(s): {', '.join(unknown)}")

    ok = True
    for tid in tids:
        print(f"[{tid}] running {args.model}#{args.effort} via opencode...", flush=True)
        ok = run_task(tid, args.model, args.effort, args.family, args.sample,
                      args.outdir, args.timeout, args.overwrite) and ok
    print("DONE" if ok else "DONE WITH FAILURES (see invalid records)")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
