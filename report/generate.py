#!/usr/bin/env python3
"""Generate the MERC report (site/report.html) from graded results.

Data-driven sections (regenerate automatically as results change):
  masthead stats, the floors table (§1), cost-vs-time scatter, the results
  table (§3), the cost ladder (inside F2), per-task cards (from
  tasks/*/README.md). {{COST:family@effort}}, {{COST10:...}} (ten original
  tasks) and {{MIN:...}} fill a configuration's figures into prose.
Editorial sections (curated prose — update by hand when the data changes
materially): the §1 answer, confidence list and takeaways in template.html;
findings, method, "Which configuration to use" (decisions.html), "Vendor
claims, checked" (scoreboard.html) and limits in report/fragments/. Adding a model to the grid is a data AND
prose change: follow the checklist in docs/adding-a-model.md and run
`make lint-prose`.

Usage: python report/generate.py   ->  site/report.html
"""
import html
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "runner"))
from run import HOSTED_PRICES  # noqa: E402  (price tables live with the runner)
FRAG = os.path.join(ROOT, "report", "fragments")
CFG = json.load(open(os.path.join(ROOT, "report", "config.json")))
# 13 core tasks decide the reliability floors: the ten original tasks plus the
# three long simulations (T13 TALLY-12, T14 cold-chain, T15 Quarry Duel) added
# in September 2026. They are scored exactly like the others.
CORE = ["T1", "T2", "T3", "T4", "T5A", "T6", "T7", "T8", "T9", "T10",
        "T13", "T14", "T15"]
EXTRA = ["E", "T5B"]
TOTALS = {"T1": 16, "T2": 8, "T3": 6, "T4": 10, "T5A": 3, "T6": 13, "T7": 20,
          "T8": 8, "T9": 7, "T10": 7, "E": 5, "T5B": 6,
          "T13": 80, "T14": 60, "T15": 1000}
# task -> (short column header, full name)
NAMES = {
    "T1": ("Math", "Mental math"),
    "T2": ("Trace", "Code trace"),
    "T3": ("Ledger", "Ledger audit"),
    "T4": ("Constraints", "Constraint gauntlet"),
    "T5A": ("Puzzles (5)", "Logic puzzles, 5 attributes"),
    "T6": ("CSV", "Strict CSV normalization"),
    "T7": ("Recall", "Knowledge recall"),
    "T8": ("Regex", "Regex writing without testing"),
    "T9": ("Bugs", "Bug review without tools"),
    "T10": ("Robots", "State simulation (warehouse robots)"),
    "T13": ("TALLY-12", "TALLY-12 register machine"),
    "T14": ("Cold-chain", "Cold-chain depot network"),
    "T15": ("Quarry Duel", "Quarry Duel, a 200-turn game"),
    "E": ("Subtle bugs", "Subtle semantic bugs"),
    "T5B": ("Puzzles (4)", "Logic puzzles, 4 attributes, minimal clues"),
}
SIMS = ["T13", "T14", "T15"]
ORIGINAL = [t for t in CORE if t not in SIMS]
GROUPS = [("Ten original tasks", ORIGINAL),
          ("Three long simulations", SIMS),
          ("Supplementary (not in totals)", EXTRA)]
TASK_DIR = {
    "T1": "t01-mental-math", "T2": "t02-code-trace", "T3": "t03-ledger-audit",
    "T4": "t04-constraint-gauntlet", "T5A": "t05-logic-puzzles-5attr",
    "T5B": "t05b-logic-puzzles-4attr", "T6": "t06-strict-csv",
    "T7": "t07-knowledge-recall", "T8": "t08-regex-writing",
    "T9": "t09-bug-review", "T10": "t10-state-simulation",
    "E": "e-subtle-bugs", "T13": "t13-tally12-register-machine",
    "T14": "t14-cold-chain-depots", "T15": "t15-quarry-duel",
}
EFFORT_ORDER = ["none", "low", "medium", "high", "xhigh", "max"]


def config_sort_key(cfg):
    fam, eff = cfg.split("@")
    fams = [m["family"] for m in CFG["models"]]
    return (CFG["groups"].index(group_of(cfg)),
            fams.index(fam) if fam in fams else 99,
            EFFORT_ORDER.index(eff) if eff in EFFORT_ORDER else 99)


def model_meta(fam):
    for m in CFG["models"]:
        if m["family"] == fam:
            return m
    return {"family": fam, "name": fam, "color": "var(--muted)",
            "price": "", "note": "community-added model"}


def group_of(cfg):
    """The config.json group of a configuration or family; a model that names
    none belongs to the first."""
    key = model_meta(cfg.split("@")[0]).get("group", CFG["groups"][0]["key"])
    return next(g for g in CFG["groups"] if g["key"] == key)


def is_side(cfg):
    """True for a model in a "side_comparison" group (the open models): shown in
    the tables and the chart as a block of its own, but never counted, ranked or
    named cheapest."""
    return bool(group_of(cfg).get("side_comparison"))


def side_groups(present):
    """[(group, [model, ...])] for the side-comparison groups with results."""
    fams = {c.split("@")[0] for c in present}
    out = []
    for g in CFG["groups"]:
        mine = [m for m in CFG["models"]
                if m["family"] in fams and group_of(m["family"]) is g]
        if g.get("side_comparison") and mine:
            out.append((g, mine))
    return out


def price_text(meta):
    """The list price shown beside a model's name; for a locally run model, the
    hosted price its equivalent cost is computed at."""
    p = HOSTED_PRICES.get(meta["family"])
    if p:
        return (f'ran locally; † at a hosted ${p["input"]:.2f} in / '
                f'${p["output"]:.2f} out per million tokens')
    return meta.get("price", "")


def cfg_name(cfg, sep=" @ "):
    """'sonnet56@medium' -> 'Sonnet 5.6 @ medium'."""
    fam, eff = cfg.split("@")
    return f"{model_meta(fam)['name']}{sep}{eff}"


def fmt_min(seconds):
    """Minutes, with a decimal below 10 so that close short times stay apart."""
    m = seconds / 60
    return f"{m:.1f}" if m < 10 else f"{m:.0f}"


def fmt_cost(v, sign="$"):
    """A sweep total's cost: † marks a hosted equivalent, 'n/a' no price at all."""
    if v["unpriced"]:
        return "n/a"
    return (f'{"≈" if v["approx"] else ""}{sign}{v["cost"]:.2f}'
            f'{"†" if v["hosted"] else ""}')


def sweep_totals(summary, only=None):
    """{cfg: {cost, dur, clean, approx, hosted, unpriced}} over CORE (or the tasks
    in `only`), in display order, for the configurations that cover all of those
    tasks. hosted: the cost is hosted_cost_usd, what a locally run model's tokens
    would cost at a provider, not spending. unpriced: no task has either cost, so
    the cost of 0 is not a figure."""
    wanted = only or CORE
    out = {}
    for cfg in sorted(summary, key=config_sort_key):
        tasks = summary[cfg]
        if any(t not in tasks for t in wanted):
            continue
        cells = [tasks[t] for t in wanted]
        hosted = any("hosted_cost_usd" in c for c in cells)
        costs = [c.get("hosted_cost_usd" if hosted else "cost_usd") for c in cells]
        unpriced = not any(costs)
        out[cfg] = {
            "cost": sum(c or 0 for c in costs),
            "dur": sum(c["duration_s"] or 0 for c in cells),
            "clean": all(tasks[t]["score_min"] == TOTALS[t] for t in wanted),
            "approx": not unpriced and any(
                k is None or c.get("cost_estimated") for k, c in zip(costs, cells)),
            "hosted": hosted,
            "unpriced": unpriced,
        }
    return out


def find_floors(totals):
    """{family: cfg} — each family's cheapest clean configuration
    (side-comparison models have none)."""
    floors = {}
    for cfg, v in totals.items():
        if is_side(cfg):
            continue
        fam = cfg.split("@")[0]
        if v["clean"] and (fam not in floors
                           or v["cost"] < totals[floors[fam]]["cost"]):
            floors[fam] = cfg
    return floors


def join_words(items, last="or"):
    items = list(items)
    return items[0] if len(items) == 1 else \
        f"{', '.join(items[:-1])} {last} {items[-1]}"


def build_floors(totals, floors):
    """§1 table: each model's cheapest clean configuration, cheapest first
    (models without a price last)."""
    rows = []
    for fam, cfg in sorted(floors.items(), key=lambda kv: (
            totals[kv[1]]["unpriced"], totals[kv[1]]["cost"])):
        eff, v = cfg.split("@")[1], totals[cfg]
        runs = [(c.split("@")[1], t["clean"]) for c, t in totals.items()
                if c.split("@")[0] == fam and c != cfg]
        clean = [e for e, ok in runs if ok]
        above = [e for e, ok in runs if not ok
                 and EFFORT_ORDER.index(e) > EFFORT_ORDER.index(eff)]
        other = ", ".join(clean) or "none"
        if above:
            other += f" (not {join_words(above)})"
        rows.append(
            f'<tr><th scope="row" style="color:{model_meta(fam)["color"]}">'
            f'{html.escape(model_meta(fam)["name"])}</th><td data-l="Cheapest clean effort">{eff}</td>'
            f'<td class="num" data-l="Cost, {len(CORE)} tasks">{fmt_cost(v)}</td>'
            f'<td class="num" data-l="Time">{fmt_min(v["dur"])} min</td>'
            f'<td data-l="Other clean efforts">{other}</td></tr>')
    never = [m["name"] for m in CFG["models"] if m["family"] not in floors
             and not is_side(m["family"])
             and any(c.split("@")[0] == m["family"] for c in totals)]
    note = f"Never clean at any effort: {', '.join(never)}." if never else ""
    for g, models in side_groups(totals):
        aside = []
        for m in models:
            clean = [c.split("@")[1] for c, v in totals.items()
                     if c.split("@")[0] == m["family"] and v["clean"]]
            aside.append(f'{m["name"]}, ' + (f'clean at {join_words(clean, "and")}'
                                             if clean else "never clean"))
        note += f" {g['name']}, not ranked: {'; '.join(aside)}."
    note = f'<p class="note">{html.escape(note.strip())}</p>' if note else ""
    return ('<div class="tablewrap"><table class="stack floors"><thead><tr>'
            '<th scope="col">Model</th><th scope="col">Cheapest clean effort</th>'
            f'<th scope="col" class="num">Cost, {len(CORE)} tasks</th>'
            '<th scope="col" class="num">Time</th>'
            '<th scope="col">Other clean efforts</th></tr></thead><tbody>'
            + "\n".join(rows) + '</tbody></table></div>' + note)


def cost_marks(totals):
    """Explains the † and n/a that fmt_cost can print, where they occur."""
    out = ""
    if any(v["hosted"] for v in totals.values()):
        out += (" † = equivalent hosted cost: the model ran locally and this was "
                "not spent.")
    if any(v["unpriced"] for v in totals.values()):
        out += " n/a = no price."
    return out


def build_hosted_note(totals):
    """Under the chart: what the locally run models' cost is and is not, and
    what the same runs would come to as rented hardware or electricity."""
    out = []
    for m in CFG["models"]:
        mine = [v for c, v in totals.items()
                if c.split("@")[0] == m["family"] and v["hosted"]]
        if not mine:
            continue
        p, a = HOSTED_PRICES[m["family"]], CFG["local_run_assumptions"]
        hours = sorted(v["dur"] / 3600 for v in mine)

        def span(rate):
            return f"${hours[0] * rate:.2f}–{hours[-1] * rate:.2f}"
        out.append(
            f'<p class="note hosted"><b>† {html.escape(m["name"])} ran locally; its '
            'cost is an equivalent hosted cost, not money spent.</b> It is the tokens '
            f'it used, at ${p["input"]:.2f} in / ${p["output"]:.2f} out per million: '
            f'{html.escape(p["source"])}, checked {p["checked"]}. It is not in this '
            'report’s total and is not ranked against the Claude models. For scale, '
            f'over the same {len(CORE)} tasks from its fastest to its slowest effort: '
            f'renting a {html.escape(a["gpu"])} for the run time would come to '
            f'{span(a["rent_usd_per_hour"])} (assuming ${a["rent_usd_per_hour"]:.2f} an '
            f'hour), electricity to {span(a["watts"] / 1000 * a["usd_per_kwh"])} '
            f'(assuming {a["watts"]} W and ${a["usd_per_kwh"]:.2f} per kWh). The GPU '
            'model is itself an assumption; the run records do not name it.</p>')
    return "\n".join(out)


def build_ladder(totals):
    """Cost and time of every model at every effort (placed inside F2)."""
    efforts = [e for e in EFFORT_ORDER
               if any(c.split("@")[1] == e for c in totals)]
    fams = []
    for cfg in totals:
        if cfg.split("@")[0] not in fams:
            fams.append(cfg.split("@")[0])
    rows = []
    last_group = group_of(fams[0]) if fams else None
    for fam in fams:
        if group_of(fam) is not last_group:
            last_group = group_of(fam)
            rows.append(f'</tbody><tbody><tr><th scope="rowgroup" class="mgroup" '
                        f'colspan="{len(efforts) + 1}">'
                        f'{html.escape(last_group["name"])}</th></tr>')
        tds = []
        for e in efforts:
            v = totals.get(f"{fam}@{e}")
            if v is None:
                tds.append('<td class="num na">–</td>')
                continue
            txt = f'{fmt_cost(v)} · {fmt_min(v["dur"])} min'
            tds.append(f'<td class="num clean"><b>{txt} ★</b></td>'
                       if v["clean"] else f'<td class="num">{txt}</td>')
        rows.append(f'<tr><th scope="row" style="color:{model_meta(fam)["color"]}">'
                    f'{html.escape(model_meta(fam)["name"])}</th>'
                    f'{"".join(tds)}</tr>')
    return ('<p class="swipe">Scroll the table sideways to see every effort →</p>'
            '<div class="tablewrap" id="ladder" tabindex="0" role="region" '
            'aria-label="Cost and time by effort">'
            f'<table class="ladder"><caption>Cost and time for the {len(CORE)} core '
            f'tasks, by effort. ★ = clean. – = not run.{cost_marks(totals)}</caption><thead><tr>'
            '<th scope="col">Model</th>'
            + "".join(f'<th scope="col" class="num">{e}</th>' for e in efforts)
            + '</tr></thead><tbody>' + "\n".join(rows) + '</tbody></table></div>')


def cell(c, total):
    if c is None:
        return '<td class="cell na">—</td>'
    lo, hi, n = c["score_min"], c["score_max"], c["n"]

    def fmt(v):  # fractional partial-credit scores on the big simulations round to whole points
        return f"{v:.0f}" if total > 20 or float(v).is_integer() else f"{v:g}"
    if lo == hi:
        txt = fmt(lo)
    elif fmt(lo) == fmt(hi):  # differ only after the point: keep a decimal
        txt = f"{lo:.3g}–{hi:.3g}" if hi >= 10 else f"{lo:.1f}–{hi:.1f}"
    else:
        txt = f"{fmt(lo)}–{fmt(hi)}"
    if lo == total:
        klass = ""
    elif lo <= total * 0.6:
        klass = " bad"
    else:
        klass = " miss"
    title = f' title="{n} run{"s" if n > 1 else ""}"' if n != 2 else ""
    return f'<td class="cell{klass}"{title}>{txt}</td>'


def build_map(summary, totals, floors):
    """§3: one row per configuration, one column per task."""
    configs = sorted(summary, key=config_sort_key)
    tasks_shown = [t for _, ts in GROUPS for t in ts]
    first = {ts[0] for _, ts in GROUPS}

    def edge(t):  # a gap before each task group
        return ' class="edge"' if t in first else ""
    head = ['<thead><tr><th scope="col" rowspan="2" class="rl">Configuration</th>'
            f'<th scope="col" rowspan="2">Cost, {len(CORE)} tasks<br>(USD)</th>'
            f'<th scope="col" rowspan="2">Time, {len(CORE)} tasks</th>']
    head += [f'<th scope="colgroup" colspan="{len(ts)}" class="tgroup">{name}</th>'
             for name, ts in GROUPS]
    head.append('</tr><tr>')
    for t in tasks_shown:
        short, full = NAMES[t]
        head.append(f'<th scope="col"{edge(t)}><a href="#{t.lower()}" '
                    f'title="{html.escape(full)} ({t})">{html.escape(short)}</a>'
                    f'<small>{t}<br>/{TOTALS[t]}</small></th>')
    head.append('</tr></thead>')
    rows = []
    last_fam = None
    last_group = CFG["groups"][0]
    n_cells = n_more = 0
    single = []  # models with cells that hold one run only
    any_missing = any_approx = False
    for cfg in configs:
        fam, _ = cfg.split("@")
        tasks = summary[cfg]
        meta = model_meta(fam)
        if fam != last_fam:
            tag = " · prior generation" if meta.get("prior_generation") else ""
            price = f" · {price_text(meta)}" if price_text(meta) else ""
            band = ""
            if group_of(fam) is not last_group:
                last_group = group_of(fam)
                band = (f'<tbody><tr><th scope="rowgroup" class="grp mgroup" '
                        f'colspan="{len(tasks_shown) + 3}"><span>'
                        f'{html.escape(last_group["name"])}</span></th></tr></tbody>')
            rows.append(('</tbody>' if last_fam else '') + band
                        + f'<tbody><tr><th scope="rowgroup" colspan="{len(tasks_shown) + 3}" '
                        f'class="grp"><span style="color:{meta["color"]}">'
                        f'{html.escape(meta["name"])}{html.escape(price)}{tag}'
                        '</span></th></tr>')
            last_fam = fam
        v = totals.get(cfg)
        for t in tasks_shown:
            if t in tasks:
                n_cells += 1
                n_more += tasks[t]["n"] > 2
                if tasks[t]["n"] == 1 and meta["name"] not in single:
                    single.append(meta["name"])
            else:
                any_missing = True
        name = html.escape(cfg_name(cfg))
        if v and v["clean"]:
            name = f"<b>{name} ★</b>"
        if v:
            any_approx = any_approx or v["approx"]
            win = " win" if floors.get(fam) == cfg else ""
            stats = (f'<td class="cell stat{win}">{fmt_cost(v, "")}</td>'
                     f'<td class="cell stat">{fmt_min(v["dur"])} min</td>')
        else:
            stats = '<td class="cell stat">—</td><td class="cell stat">—</td>'
        rows.append(f'<tr><th scope="row" class="rl">{name}</th>{stats}'
                    + "".join(cell(tasks.get(t), TOTALS[t]) for t in tasks_shown)
                    + '</tr>')
    rows.append('</tbody>')
    legend = ''
    if any_missing:
        legend = ('<span><span class="sw" style="background:var(--wash)"></span>'
                  'not run</span>')
    note = "Most cells hold two runs"
    if n_more:
        note = (f"Two runs per cell, except {n_more} of {n_cells} cells with three "
                "or four (hover shows the count)")
    note += "."
    if single:
        note += (f" {join_words(map(html.escape, single), 'and')}: some or all "
                 "cells hold a single run, so those rows are not replicated.")
    note += cost_marks(totals)
    if any_approx:
        note += (" ≈ marks totals containing estimated costs "
                 "(see docs/methodology.md).")
    return ('<table class="heat">' + "".join(head) + "\n".join(rows) + '</table>',
            legend, note)


def build_scatter(summary):
    """Scatter of full-coverage configs: x=cost, y=time, size=reliability.

    Reliability = mean share of points dropped per task (in %) across every
    sample of that config (0 % -> the biggest circle); a percentage so that
    the 1000-point Quarry Duel weighs the same as the 6-point ledger. Replicated
    configs (n>=2 on all core tasks) render solid; single-sample render
    outlined. A continuous encoding: no binary perfect/imperfect flag.
    A locally run model is placed at its hosted-equivalent cost; one without any
    price cannot be placed and is left out. Models of a group with a "marker" in
    config.json (the open models) are drawn in that shape.

    Families flagged "prior_generation" in config.json are hidden by default.
    Axes and label positions are computed here, not in the browser, so the
    chart is drawn twice (current families only, and all) and the page's
    toggle swaps the two.
    """
    import csv as _csv
    by_cell = {}
    with open(os.path.join(ROOT, "results", "scores.csv")) as f:
        for r in _csv.DictReader(f):
            if r["task"] in CORE:
                by_cell.setdefault(
                    (f"{r['family']}@{r['effort']}", r["task"]),
                    []).append(float(r["score"]))
    pts = []
    totals = sweep_totals(summary)
    for cfg, v in totals.items():
        if v["unpriced"]:
            print(f"warning: {cfg} has no price, so it is not in the chart")
            continue
        covered = CORE
        cost, dur = v["cost"], v["dur"] / 60
        avg_dropped = sum(
            100.0 * (TOTALS[t] - sum(by_cell[(cfg, t)]) / len(by_cell[(cfg, t)]))
            / TOTALS[t] for t in covered) / len(covered)
        n_rep = min(len(by_cell[(cfg, t)]) for t in covered)
        pts.append((cfg, cost, dur, avg_dropped, n_rep))
    clean = {c for c, v in totals.items() if v["clean"]}
    current = [p for p in pts if not is_prior(p[0])]
    if not current or len(current) == len(pts):  # nothing to hide
        return scatter_legend(pts, False) + "\n" + scatter_svg(pts, clean)
    return (scatter_legend(pts, True)
            + '\n<div data-view="current">\n' + scatter_svg(current, clean)
            + '\n</div>\n<div data-view="all" hidden>\n' + scatter_svg(pts, clean)
            + '\n</div>')


def is_prior(cfg):
    return bool(model_meta(cfg.split("@")[0]).get("prior_generation"))


# Plot rectangle (inside the axis lines) that every label must stay within.
PLOT = (63, 21, 699, 357)
COST_TICKS = [0.01, 0.02, 0.05, 0.1, 0.2, 0.5, 1, 2, 3, 5, 7, 10, 15, 20, 30, 50]


def dot_radius(avg_dropped):
    """Circle size from mean % of points dropped per task: 0 % is the biggest,
    each further 4 % halves the part above the minimum, so order is kept and no
    point shrinks to a speck."""
    return 2 + 3.5 * 2 ** (-avg_dropped / 4.0)


RING = 2.6  # gap between a diamond and its outline


def marker(cfg, x, y, r, attrs, color):
    """A configuration's mark in its group's shape; the diamond is as large in
    area as the circle of radius r, inside an outline that keeps the shape
    recognisable when it is small."""
    if group_of(cfg).get("marker") == "diamond":
        def points(d):
            return (f"{x:.1f},{y - d:.1f} {x + d:.1f},{y:.1f} "
                    f"{x:.1f},{y + d:.1f} {x - d:.1f},{y:.1f}")
        d = r * 1.2533
        return (f'<polygon points="{points(d + RING)}" fill="none" '
                f'stroke="{color}"></polygon>'
                f'<polygon class="dot" points="{points(d)}" {attrs}></polygon>')
    return f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" {attrs}></circle>'


def place_labels(dots):
    """Choose a spot for each point label: {cfg: (box, leader or None) or None}.

    dots: (cfg, x, y, radius, is_prior, label text). Each label picks from a ring of
    candidate boxes around its dot, scored by distance plus heavy penalties for
    covering a label, dot or leader line; labels are then re-placed in turn
    until none can improve. Current models settle first, prior-generation ones
    fit around them, and a prior label with no clean spot is dropped.
    Deterministic: no randomness, ties go to the earlier candidate.
    """
    import math
    hard = 1000.0

    def hits(a, b, pad=0.0):
        return (a[0] < b[2] + pad and a[2] > b[0] - pad
                and a[1] < b[3] + pad and a[3] > b[1] - pad)

    def box_dist(b, x, y):
        return math.hypot(max(b[0] - x, 0, x - b[2]), max(b[1] - y, 0, y - b[3]))

    def seg_dist(s, x, y):
        dx, dy = s[2] - s[0], s[3] - s[1]
        t = ((x - s[0]) * dx + (y - s[1]) * dy) / ((dx * dx + dy * dy) or 1)
        t = min(1, max(0, t))
        return math.hypot(s[0] + t * dx - x, s[1] + t * dy - y)

    def seg_hits_box(s, b, pad=1.0):
        t0, t1 = 0.0, 1.0
        for k in (0, 1):
            d, lo, hi = s[k + 2] - s[k], b[k] - pad - s[k], b[k + 2] + pad - s[k]
            if abs(d) < 1e-9:
                if lo > 0 or hi < 0:
                    return False
                continue
            t0, t1 = max(t0, min(lo / d, hi / d)), min(t1, max(lo / d, hi / d))
        return t0 <= t1

    def segs_cross(a, b):
        def side(s, x, y):
            return (s[2] - s[0]) * (y - s[1]) - (s[3] - s[1]) * (x - s[0])
        return (side(a, b[0], b[1]) * side(a, b[2], b[3]) < 0
                and side(b, a[0], a[1]) * side(b, a[2], a[3]) < 0)

    def candidates(i):
        """(fixed cost, box, leader) options, the clash-free-of-dots part."""
        _, x, y, r, _, text = dots[i]
        w, h = len(text) * 5.15 + 1, 9.5
        out = []
        for gap in (3, 7, 12, 18, 25, 33, 42, 52, 64):
            for k in range(24):
                a = math.radians(15 * k - 90)  # start above, go clockwise
                ux, uy = math.cos(a), math.sin(a)
                # slide the box out along the ray until it clears the dot by gap
                d, b = 0.0, (x, y, x, y)
                while box_dist(b, x, y) < r + gap:
                    d += 0.5
                    cx, cy = x + ux * d, y + uy * d
                    b = (cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
                if (b[0] < PLOT[0] or b[1] < PLOT[1]
                        or b[2] > PLOT[2] or b[3] > PLOT[3]):
                    continue
                near = box_dist(b, x, y)
                others = [o for j, o in enumerate(dots) if j != i]
                cost = near
                cost += hard * sum(box_dist(b, o[1], o[2]) < o[3] + 1
                                   for o in others)
                # a leader wherever the label is not plainly next to its own dot
                line = None
                if near > r + 5 or any(box_dist(b, o[1], o[2]) < near + 3
                                       for o in others):
                    ex = min(max(x, b[0] - 1), b[2] + 1)  # stop short of the text
                    ey = min(max(y, b[1]), b[3])
                    f = r / math.hypot(ex - x, ey - y)  # start at the dot's rim
                    line = (x + f * (ex - x), y + f * (ey - y), ex, ey)
                    cost += 6
                    # dots that overlap this one get no margin
                    cost += hard / 4 * sum(
                        seg_dist(line, o[1], o[2]) < o[3]
                        + (math.hypot(o[1] - x, o[2] - y) > r + o[3] + 1)
                        for o in others)
                out.append((cost, b, line))
        return out

    def clash(b, line, other):
        ob, oline = other
        c = hard if hits(b, ob, 1.0) else 0.0
        if line and seg_hits_box(line, ob):
            c += hard / 2
        if oline and seg_hits_box(oline, b):
            c += hard / 2
        if line and oline and segs_cross(line, oline):
            c += hard / 4
        return c

    chosen = {}
    options = [candidates(i) for i in range(len(dots))]

    def total(group):
        """Summed cost of the group's labels, each clash seen from both ends."""
        return sum(best(i, [chosen[i]])[0] for i in group)

    def best(i, only=None):
        rest = [v for j, v in chosen.items() if j != i]
        return min(((c + sum(clash(b, ln, o) for o in rest), k)
                    for k, (c, b, ln) in enumerate(options[i])
                    if only is None or (b, ln) in only))

    for tier in (False, True):
        group = [i for i, d in enumerate(dots) if d[4] == tier]
        # most crowded first, so they get the pick of the space
        group.sort(key=lambda i: (-sum(
            math.hypot(dots[i][1] - o[1], dots[i][2] - o[2]) < 60 for o in dots), i))
        for _ in range(30):
            moved = False
            for i in group:
                k = best(i)[1]
                if chosen.get(i) != options[i][k][1:]:
                    chosen[i] = options[i][k][1:]
                    moved = True
            if not moved:
                break
        # a label still in trouble may take a spot and push its neighbours on
        for i in group:
            if best(i)[0] < hard / 4:
                continue
            score, keep = total(group), dict(chosen)
            for c, b, ln in options[i]:
                if c >= hard / 4:
                    continue
                trial = dict(keep)
                trial[i] = (b, ln)
                chosen.clear()
                chosen.update(trial)
                for j in group:
                    if j != i and clash(b, ln, trial[j]):
                        chosen[j] = options[j][best(j)[1]][1:]
                new = total(group)
                if new < score - 1e-6:
                    score, keep = new, dict(chosen)
            chosen.clear()
            chosen.update(keep)
        if tier:
            for i in sorted(group, key=lambda i: (-best(i)[0], i)):
                if best(i)[0] >= hard / 4:
                    del chosen[i]
    return {d[0]: chosen.get(i) for i, d in enumerate(dots)}


def scatter_svg(pts, clean):
    """One SVG, with axes and label placement fitted to the given points."""
    import math
    # current models claim label space first
    pts = sorted(pts, key=lambda p: is_prior(p[0]))
    # log scale on both axes: spreads the congested low-cost/low-time cluster
    min_c = min(p[1] for p in pts) / 1.25
    # start on a tick, so that the cheapest points have a labelled one to their left
    min_c = max((t for t in COST_TICKS if t <= min_c), default=min_c)
    max_c = max(p[1] for p in pts) * 1.25
    min_d = min(p[2] for p in pts) / 1.25
    max_d = max(p[2] for p in pts) * 1.25

    def sx(cost):
        return 60 + (math.log(cost) - math.log(min_c)) / \
            (math.log(max_c) - math.log(min_c)) * 640

    def sy(dur):
        return 360 - (math.log(dur) - math.log(min_d)) / \
            (math.log(max_d) - math.log(min_d)) * 340

    coords = [(cfg, cost, dur, avg_dropped, n_rep, sx(cost), sy(dur),
               dot_radius(avg_dropped))
              for cfg, cost, dur, avg_dropped, n_rep in pts]
    names = {}
    for cfg, *_ in coords:
        fam, eff = cfg.split("@")
        meta = model_meta(fam)  # chart_name: optional shorter name for the labels
        names[cfg] = (f'{meta.get("chart_name", meta["name"])} {eff}'
                      + (" ★" if cfg in clean else ""))
    labels = place_labels([(c[0], c[5], c[6],
                            c[7] + (RING if group_of(c[0]).get("marker") else 0), is_prior(c[0]), names[c[0]])
                           for c in coords])

    svg = ['<div class="chartwrap"><svg viewBox="0 0 720 400" role="group" '
           'aria-label="Cost against time for each configuration; the same '
           'totals are in Results by task">']
    svg.append('<text class="axis key" x="470" y="13" text-anchor="end">'
               'points dropped per task, on average:</text>')
    for i, d in enumerate((0, 4, 10)):
        kx = 484 + 48 * i
        svg.append(f'<circle cx="{kx}" cy="10" r="{dot_radius(d):.1f}" '
                   'fill="var(--muted)"></circle>'
                   f'<text class="axis key" x="{kx + 9}" y="13">{d}%</text>')
    for v in COST_TICKS:
        if min_c <= v <= max_c:
            gx = sx(v)
            svg.append(f'<line class="grid" x1="{gx:.0f}" y1="20" x2="{gx:.0f}" '
                       f'y2="360" opacity=".5"></line>'
                       f'<text class="axis" x="{gx:.0f}" y="374" '
                       f'text-anchor="middle">${v:{"g" if v >= 1 else ".2f"}}</text>')
    for v in [1, 2, 3, 5, 10, 15, 20, 30, 45, 60, 90, 120, 180]:
        if min_d <= v <= max_d:
            gy = sy(v)
            svg.append(f'<line class="grid" x1="60" y1="{gy:.0f}" x2="700" '
                       f'y2="{gy:.0f}" opacity=".5"></line>'
                       f'<text class="axis" x="54" y="{gy+3:.0f}" '
                       f'text-anchor="end">{v}m</text>')
    svg.append('<line class="grid" x1="60" y1="360" x2="700" y2="360"></line>')
    svg.append('<line class="grid" x1="60" y1="20" x2="60" y2="360"></line>')
    svg.append('<text class="axis" x="380" y="392" text-anchor="middle">'
               f'cost for the {len(CORE)} core tasks (USD, log scale)</text>')
    svg.append('<text class="axis" x="14" y="190" transform="rotate(-90 14 190)" '
               'text-anchor="middle">time, one task after another (minutes, log scale)</text>')
    marks = []
    for cfg, cost, dur, avg_dropped, n_rep, x, y, r in coords:
        fam = cfg.split("@")[0]
        color = model_meta(fam)["color"]
        drop_txt = ("0" if avg_dropped < 0.005
                    else f"{avg_dropped:.1f}".rstrip("0").rstrip("."))
        spent = "" if fam not in HOSTED_PRICES else " hosted equivalent, not spent"
        stats = (f"${cost:.2f}{spent} · {fmt_min(dur * 60)} min · {drop_txt}% of points dropped "
                 f"per task on average · {n_rep} run{'s' if n_rep != 1 else ''} per task"
                 + (" · clean" if cfg in clean else ""))
        replicated = n_rep >= 2
        disc = marker(cfg, x, y, r, f'fill="{color}"' if replicated else
                      f'fill="{color}" fill-opacity=".22" stroke="{color}" '
                      'stroke-width="1.4"', color)
        leader = text = ""
        if labels[cfg]:  # None: no clean spot, the hover tooltip names it
            (x0, y0, x1, y1), line = labels[cfg]
            text = (f'<text class="pt-label" x="{(x0 + x1) / 2:.1f}" '
                    f'y="{y1 - 2:.1f}" text-anchor="middle" fill="{color}">'
                    f'{html.escape(names[cfg])}</text>')
            if line:
                leader = (f'<line class="leader" x1="{line[0]:.1f}" '
                          f'y1="{line[1]:.1f}" x2="{line[2]:.1f}" '
                          f'y2="{line[3]:.1f}" style="stroke:{color}"></line>')
        klass = "pt prior" if is_prior(cfg) else "pt"
        marks.append(
            f'<g class="{klass}" tabindex="0" role="img" '
            f'aria-label="{html.escape(cfg_name(cfg) + ": " + stats)}" '
            f'data-fam="{html.escape(fam)}" '
            f'data-stats="{html.escape(stats)}" '
            f'data-cfg="{html.escape(cfg_name(cfg))}">{leader}'
            f'<circle class="hit" cx="{x:.1f}" cy="{y:.1f}" r="14" fill="transparent"></circle>'
            f'{disc}'
            f'{text}</g>')
    svg.extend(reversed(marks))  # current models paint on top
    svg.append("</svg></div>")
    return "\n".join(svg)


def scatter_legend(pts, toggle):
    """Per-family checkboxes, one row per model group with its marker, plus the
    prior-generation toggle if wanted."""
    fams_present = []
    for cfg, *_ in pts:
        f = cfg.split("@")[0]
        if f not in fams_present:
            fams_present.append(f)

    def box(f):
        meta = model_meta(f)
        return (f'<label style="color:{meta["color"]}">'
                f'<input type="checkbox" checked data-famtoggle="{html.escape(f)}">'
                f'{html.escape(meta["name"])}</label>')

    def row(group, fams):
        key = marker(fams[0], 7, 7, 2.8 if group.get("marker") else 5,
                     'fill="currentColor"', "currentColor")
        return ('<div class="famtoggle"><span class="ft-hint">'
                f'<svg width="14" height="14" aria-hidden="true">{key}</svg>'
                f'{html.escape(group["name"])}:</span>'
                + "\n".join(box(f) for f in fams) + '</div>')

    prior = [f for f in fams_present if toggle and is_prior(f)]
    rows = []
    for g in CFG["groups"]:
        fams = [f for f in fams_present if f not in prior and group_of(f) is g]
        if fams:
            rows.append(row(g, fams))
    legend = rows[:1]
    if prior:
        legend.append('<div class="famtoggle"><label class="ft-prior">'
                      '<input type="checkbox" data-priortoggle autocomplete="off">'
                      f'Show older models ({len(prior)})</label>'
                      '<span class="ft-group" data-priorfams hidden>')
        legend += [box(f) for f in prior]
        legend.append('</span></div>')
    legend += rows[1:]
    return "\n".join(legend)


def md_inline(text):
    """Escape README text and render the little markdown the cards use."""
    out = html.escape(text.strip())
    out = re.sub(r"`([^`]+)`", r"<code>\1</code>", out)
    out = re.sub(r"(?<=\w)@(?=(?:low|medium|high|xhigh|max)\b)", " @ ", out)
    return out.replace(" -- ", " – ")


def md_blocks(text):
    """README paragraphs and '- ' lists -> HTML."""
    out = []
    for block in re.split(r"\n\s*\n", text.strip()):
        if block.startswith("- "):
            items = re.split(r"\n(?=- )", block)
            out.append("<ul>" + "".join(f"<li>{md_inline(i[2:])}</li>"
                                        for i in items) + "</ul>")
        else:
            out.append(f"<p>{md_inline(block)}</p>")
    return "".join(out)


def fmt_small_cost(v):
    return f"${v:.2f}" if v >= 0.01 else f"${v:.1g}"


def task_verdict(t, summary):
    """'Full marks in every run: 36 of 56 configurations. Cheapest: ...'
    Side-comparison models are left out of both and get their own count."""
    everyone = {c: v[t] for c, v in summary.items() if t in v}
    ran = {c: v for c, v in everyone.items() if not is_side(c)}
    full = {c: v for c, v in ran.items() if v["score_min"] == TOTALS[t]}
    line = (f"Full marks in every run: {len(full)} of {len(ran)} configurations.")
    priced = [(v["cost_usd"], v["duration_s"] or 0, c) for c, v in full.items()
              if v["cost_usd"]]  # None or 0: no price, so not "cheapest"
    if priced:
        cost, dur, cfg = min(priced)
        time = f"{dur:.0f} s" if dur < 120 else f"{dur / 60:.1f} min"
        line += (f" Cheapest of them: {cfg_name(cfg)}, {fmt_small_cost(cost)} "
                 f"and {time} a run.")
    for g, models in side_groups(everyone):
        parts = []
        for m in models:
            mine = [v for c, v in everyone.items() if c.split("@")[0] == m["family"]]
            n = sum(v["score_min"] == TOTALS[t] for v in mine)
            parts.append(f"{m['name']}, full marks at {n} of {len(mine)} efforts")
        line += f" {g['name']}, counted separately: {'; '.join(parts)}."
    return html.escape(line)


def build_cards(summary):
    out = []
    for group, tasks in GROUPS:
        out.append(f'<h3>{group}</h3>\n<div class="cards2">')
        for t in tasks:
            md = open(os.path.join(ROOT, "tasks", TASK_DIR[t], "README.md")).read()
            title = re.search(r"^# (.+)$", md, re.M).group(1)
            sub = md.split("\n\n")[1].strip()
            sub = sub[0].upper() + sub[1:].rstrip(".") + "."
            why = re.search(r"## What it tests and why\n\n(.+?)\n\n", md, re.S)
            found = re.search(r"## What we found\n\n(.+?)\s*$", md, re.S)
            found = found.group(1) if found else ""
            # the first paragraph stays visible; the rest folds away
            lead, *rest = re.split(r"\n\s*\n", found, maxsplit=1)
            more = (f'<p><b>Why this task</b>{md_inline(why.group(1))}</p>'
                    if why else "")
            if rest:
                more += f'<p><b>More on the results</b></p>{md_blocks(rest[0])}'
            out.append(
                f'<div class="tcard" id="{t.lower()}">'
                f'<h4 class="tname">{html.escape(title)}</h4>'
                f'<p>{md_inline(sub)} <span class="pts">{TOTALS[t]} points.</span></p>'
                f'<p><b>Result</b>{task_verdict(t, summary)}</p>'
                f'<p><b>Found</b>{md_inline(lead)}</p>'
                f'<details><summary>Why this task{", and more results" if rest else ""}'
                f'</summary>{more}'
                '</details></div>')
        out.append('</div>')
    return "\n".join(out)


def main():
    summary = json.load(open(os.path.join(ROOT, "results", "summary.json")))
    scores = open(os.path.join(ROOT, "results", "scores.csv")).read().count("\n") - 1
    aside = ""
    for g, models in side_groups(summary):
        n = sum(c["n"] for m in models for cfg, tasks in summary.items()
                if cfg.split("@")[0] == m["family"] for c in tasks.values())
        aside += f"<span>plus {n:,} runs of {g['name'].lower()}, for comparison</span>"
    n_aside = sum(c["n"] for cfg, tasks in summary.items() if is_side(cfg)
                  for c in tasks.values())
    # money spent on inference: cost_usd only, never hosted_cost_usd
    total_cost = 0.0
    for cfg, tasks in summary.items():
        for t, c in tasks.items():
            if c["cost_usd"]:
                total_cost += c["cost_usd"] * c["n"]
    totals = sweep_totals(summary)
    totals10 = sweep_totals(summary, ORIGINAL)
    floors = find_floors(totals)
    map_html, map_legend, map_note = build_map(summary, totals, floors)

    def frag(name):
        p = os.path.join(FRAG, name)
        return open(p).read() if os.path.exists(p) else ""

    def figure(m):
        """{{COST:cfg}}, {{COST10:cfg}}, {{MIN:cfg}} -> that configuration's total."""
        kind, cfg = m.groups()
        v = (totals10 if kind == "COST10" else totals).get(cfg)
        if v is None:
            print(f"warning: no complete results for {m.group(0)}")
            return "—"
        if kind == "MIN":
            return f"{v['dur'] / 60:.0f}"
        return fmt_cost({**v, "approx": False})

    dates = "".join(f"<li>{html.escape(d)}</li>" for d in CFG.get("dates", []))
    tpl = open(os.path.join(ROOT, "report", "template.html")).read()
    out = (tpl
           .replace("{{RUN_COUNT}}", f"{scores - n_aside:,}")
           .replace("{{COMPARISON_RUNS}}", aside)
           .replace("{{TOTAL_COST}}", f"{total_cost:,.0f}")
           .replace("{{DATES_SHORT}}", CFG.get("dates_short", ""))
           .replace("{{FLOORS}}", build_floors(totals, floors))
           .replace("{{SCATTER}}", build_scatter(summary))
           .replace("{{HOSTED_NOTE}}", build_hosted_note(totals))
           .replace("{{MAP}}", map_html)
           .replace("{{MAP_LEGEND}}", map_legend)
           .replace("{{MAP_NOTE}}", map_note)
           .replace("{{CARDS}}", build_cards(summary))
           .replace("{{FINDINGS}}", frag("findings.html"))
           .replace("{{METHOD}}", frag("method.html"))
           .replace("{{DECISIONS}}", frag("decisions.html"))
           .replace("{{SCOREBOARD}}", frag("scoreboard.html"))
           .replace("{{LIMITS}}", frag("limits.html"))
           # these two sit inside fragments, so they come last
           .replace("{{LADDER}}", build_ladder(totals))
           .replace("{{DATES}}", dates))
    out = re.sub(r"\{\{(COST|COST10|MIN):([^}]+)\}\}", figure, out)
    os.makedirs(os.path.join(ROOT, "site"), exist_ok=True)
    dest = os.path.join(ROOT, "site", "report.html")
    open(dest, "w").write(out)
    print(f"wrote {dest} ({len(out)} bytes) — {scores} runs, "
          f"{len(summary)} configs, floors: " +
          ", ".join(f"{f}:{c}" for f, c in floors.items()))


if __name__ == "__main__":
    main()
