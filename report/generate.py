#!/usr/bin/env python3
"""Generate the MERC report (site/report.html) from graded results.

Data-driven sections (regenerate automatically as results change):
  masthead stats, KPI floors, cost-vs-time scatter, the saturation map,
  per-task cards (from tasks/*/README.md).
Editorial sections (curated prose in report/fragments/*.html — update by hand
when the data changes materially): findings, method, decision charts,
external-claims scoreboard, limits. Adding a model to the grid is a data AND
prose change: follow the checklist in docs/adding-a-model.md and run
`make lint-prose`.

Usage: python report/generate.py   ->  site/report.html
"""
import glob
import html
import json
import os
import re

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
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
EFFORT_ORDER = ["none", "low", "medium", "high", "xhigh", "max"]


def config_sort_key(cfg):
    fam, eff = cfg.split("@")
    fams = [m["family"] for m in CFG["models"]]
    return (fams.index(fam) if fam in fams else 99,
            EFFORT_ORDER.index(eff) if eff in EFFORT_ORDER else 99)


def model_meta(fam):
    for m in CFG["models"]:
        if m["family"] == fam:
            return m
    return {"family": fam, "name": fam, "color": "var(--muted)",
            "price": "", "note": "community-added model"}


def cell(c, total):
    if c is None:
        return '<div class="cell na">—</div>'
    lo, hi, n = c["score_min"], c["score_max"], c["n"]

    def fmt(v):  # fractional partial-credit scores on the big simulations round to whole points
        return f"{v:.0f}" if total > 20 or float(v).is_integer() else f"{v:g}"
    txt = fmt(lo) if lo == hi else f"{fmt(lo)}–{fmt(hi)}"
    if lo == total and hi == total:
        klass = ""
    elif lo < 0:
        klass = " bad"
        txt = "✗"
    elif lo <= total * 0.6:
        klass = " bad"
        txt = f"{txt}"
    else:
        klass = " miss"
    return f'<div class="cell{klass}">{txt}</div>'


def build_map(summary):
    configs = sorted(summary.keys(), key=config_sort_key)
    rows = []
    floors = {}
    sweep_stats = {}
    last_fam = None
    for cfg in configs:
        fam, eff = cfg.split("@")
        tasks = summary[cfg]
        covered = [t for t in CORE if t in tasks]
        perfect = (len(covered) == len(CORE)
                   and all(tasks[t]["score_min"] == TOTALS[t] for t in CORE))
        tot_cost = sum((tasks[t]["cost_usd"] or 0) for t in covered)
        tot_dur = sum((tasks[t]["duration_s"] or 0) for t in covered)
        approx = any(tasks[t]["cost_usd"] is None for t in covered) or \
            any(tasks[t].get("cost_estimated") for t in covered)
        if perfect:
            sweep_stats[cfg] = (tot_cost, tot_dur)
            if fam not in floors or tot_cost < floors[fam][1]:
                floors[fam] = (cfg, tot_cost, tot_dur)
        meta = model_meta(fam)
        if fam != last_fam:
            tag = " · prior generation" if meta.get("prior_generation") else ""
            rows.append(f'<div class="rl grp" style="color:{meta["color"]}">'
                        f'{html.escape(meta["name"])} · {meta["price"]}{tag}</div>')
            last_fam = fam
        star = " ★" if perfect else ""
        label = f'<b>@{eff}{star}</b>' if perfect else f'@{eff}'
        n_note = ""
        ns = {tasks[t]["n"] for t in covered} if covered else set()
        if ns and max(ns) > 1:
            n_note = f' <span style="color:var(--muted)">(n≤{max(ns)})</span>'
        cells = "".join(cell(tasks.get(t), TOTALS[t]) for t in CORE)
        cells += "".join(cell(tasks.get(t), TOTALS[t]) for t in EXTRA)
        cost_txt = (f"{'≈' if approx else ''}{tot_cost:.2f}"
                    if len(covered) == len(CORE) else "—")
        dur_txt = f"{tot_dur/60:.0f}m" if tot_dur and len(covered) == len(CORE) else "—"
        win = ' win' if fam in floors and floors[fam][0] == cfg else ''
        rows.append(f'<div class="rl">{label}{n_note}</div>{cells}'
                    f'<div class="cell stat{win}">{cost_txt}</div>'
                    f'<div class="cell stat">{dur_txt}</div>')
    return "\n".join(rows), floors, sweep_stats


def build_scatter(sweep_stats, summary):
    """Scatter of full-coverage configs: x=cost, y=time, size=reliability.

    Reliability = mean share of points dropped per task (in %) across every
    sample of that config (0 % -> the biggest circle); a percentage so that
    the 1000-point Quarry Duel weighs the same as the 6-point ledger. Replicated
    configs (n>=2 on all core tasks) render solid; single-sample render
    outlined. A continuous encoding: no binary perfect/imperfect flag.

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
    for cfg in sorted(summary.keys(), key=config_sort_key):
        tasks = summary[cfg]
        covered = [t for t in CORE if t in tasks]
        if len(covered) != len(CORE):
            continue
        cost = sum((tasks[t]["cost_usd"] or 0) for t in covered)
        dur = sum((tasks[t]["duration_s"] or 0) for t in covered) / 60
        avg_dropped = sum(
            100.0 * (TOTALS[t] - sum(by_cell[(cfg, t)]) / len(by_cell[(cfg, t)]))
            / TOTALS[t] for t in covered) / len(covered)
        n_rep = min(len(by_cell[(cfg, t)]) for t in covered)
        pts.append((cfg, cost, dur, avg_dropped, n_rep))
    current = [p for p in pts if not is_prior(p[0])]
    if not current or len(current) == len(pts):  # nothing to hide
        return scatter_legend(pts, False) + "\n" + scatter_svg(pts)
    return (scatter_legend(pts, True)
            + '\n<div data-view="current">\n' + scatter_svg(current)
            + '\n</div>\n<div data-view="all" hidden>\n' + scatter_svg(pts)
            + '\n</div>')


def is_prior(cfg):
    return bool(model_meta(cfg.split("@")[0]).get("prior_generation"))


# Plot rectangle (inside the axis lines) that every label must stay within.
PLOT = (63, 21, 699, 357)


def place_labels(dots):
    """Choose a spot for each point label: {cfg: (box, leader or None) or None}.

    dots: (cfg, x, y, radius, is_prior). Each label picks from a ring of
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
        cfg, x, y, r, _ = dots[i]
        w, h = len(cfg) * 5.15 + 1, 9.5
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


def scatter_svg(pts):
    """One SVG, with axes and label placement fitted to the given points."""
    import math
    # current models claim label space first
    pts = sorted(pts, key=lambda p: is_prior(p[0]))
    # log scale on both axes: spreads the congested low-cost/low-time cluster
    min_c = min(p[1] for p in pts) / 1.25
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
               # exponential size decay: -1 pt barely shrinks, -5 pts halves,
               # -10 pts is a bare dot; a couple of mistakes shouldn't dominate
               max(1.3, 4.0 * 2 ** (-avg_dropped / 4.0)))
              for cfg, cost, dur, avg_dropped, n_rep in pts]
    labels = place_labels([(c[0], c[5], c[6], c[7], is_prior(c[0]))
                           for c in coords])

    svg = ['<svg viewBox="0 0 720 400" role="img" aria-label="cost vs time">']
    for v in [0.5, 1, 2, 3, 5, 7, 10, 15]:
        if min_c <= v <= max_c:
            gx = sx(v)
            svg.append(f'<line class="grid" x1="{gx:.0f}" y1="20" x2="{gx:.0f}" '
                       f'y2="360" opacity=".5"></line>'
                       f'<text class="axis" x="{gx:.0f}" y="374" '
                       f'text-anchor="middle">${v:g}</text>')
    for v in [5, 10, 15, 20, 30, 45]:
        if min_d <= v <= max_d:
            gy = sy(v)
            svg.append(f'<line class="grid" x1="60" y1="{gy:.0f}" x2="700" '
                       f'y2="{gy:.0f}" opacity=".5"></line>'
                       f'<text class="axis" x="54" y="{gy+3:.0f}" '
                       f'text-anchor="end">{v}m</text>')
    svg.append('<line class="grid" x1="60" y1="360" x2="700" y2="360"></line>')
    svg.append('<line class="grid" x1="60" y1="20" x2="60" y2="360"></line>')
    svg.append(f'<text class="axis" x="380" y="392" text-anchor="middle">'
               f'total cost, {len(CORE)} core tasks (USD, log scale) · '
               f'hover a point for its stats</text>')
    svg.append('<text class="axis" x="14" y="190" transform="rotate(-90 14 190)" '
               'text-anchor="middle">total wall-clock (minutes, log scale)</text>')
    marks = []
    for cfg, cost, dur, avg_dropped, n_rep, x, y, r in coords:
        fam = cfg.split("@")[0]
        color = model_meta(fam)["color"]
        drop_txt = ("0" if avg_dropped < 0.005
                    else f"{avg_dropped:.1f}".rstrip("0").rstrip("."))
        stats = (f"${cost:.2f} · {dur:.0f} min · −{drop_txt}% of points/task avg "
                 f"· n={n_rep}")
        replicated = n_rep >= 2
        disc = (f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" '
                f'fill="{color}"></circle>' if replicated else
                f'<circle class="dot" cx="{x:.1f}" cy="{y:.1f}" r="{r:.1f}" '
                f'fill="{color}" fill-opacity=".22" stroke="{color}" '
                f'stroke-width="1.4"></circle>')
        leader = text = ""
        if labels[cfg]:  # None: no clean spot, the hover tooltip names it
            (x0, y0, x1, y1), line = labels[cfg]
            text = (f'<text class="pt-label" x="{(x0 + x1) / 2:.1f}" '
                    f'y="{y1 - 2:.1f}" text-anchor="middle" fill="{color}">'
                    f'{html.escape(cfg)}</text>')
            if line:
                leader = (f'<line class="leader" x1="{line[0]:.1f}" '
                          f'y1="{line[1]:.1f}" x2="{line[2]:.1f}" '
                          f'y2="{line[3]:.1f}" style="stroke:{color}"></line>')
        klass = "pt prior" if is_prior(cfg) else "pt"
        marks.append(
            f'<g class="{klass}" data-fam="{html.escape(fam)}" '
            f'data-stats="{html.escape(stats)}" '
            f'data-cfg="{html.escape(cfg)}">{leader}'
            f'<circle class="hit" cx="{x:.1f}" cy="{y:.1f}" r="14" fill="transparent"></circle>'
            f'{disc}'
            f'{text}</g>')
    svg.extend(reversed(marks))  # current models paint on top
    svg.append("</svg>")
    return "\n".join(svg)


def scatter_legend(pts, toggle):
    """Per-family checkboxes, plus the prior-generation toggle if wanted."""
    fams_present = []
    for cfg, *_ in pts:
        f = cfg.split("@")[0]
        if f not in fams_present:
            fams_present.append(f)
    fams_present.sort(key=lambda f: [m["family"] for m in CFG["models"]].index(f)
                      if f in [m["family"] for m in CFG["models"]] else 99)
    def box(f):
        meta = model_meta(f)
        return (f'<label style="color:{meta["color"]}">'
                f'<input type="checkbox" checked data-famtoggle="{html.escape(f)}">'
                f'{html.escape(meta["name"])}</label>')

    prior = [f for f in fams_present if toggle and is_prior(f)]
    legend = ['<div class="famtoggle"><span class="ft-hint">show:</span>']
    legend += [box(f) for f in fams_present if f not in prior]
    legend.append('</div>')
    if prior:
        legend.append('<div class="famtoggle"><label class="ft-prior">'
                      '<input type="checkbox" data-priortoggle autocomplete="off">'
                      f'Show prior generation ({len(prior)})</label>'
                      '<span class="ft-group" data-priorfams hidden>')
        legend += [box(f) for f in prior]
        legend.append('</span></div>')
    return "\n".join(legend)


def build_cards():
    cards = []
    for d in sorted(glob.glob(os.path.join(ROOT, "tasks", "*", "README.md"))):
        md = open(d).read()
        title = re.search(r"^# (.+)$", md, re.M).group(1)
        sub = md.split("\n\n")[1].strip()
        why = re.search(r"## What it tests and why\n\n(.+?)\n\n", md, re.S)
        found = re.search(r"## What we found\n\n(.+?)\s*$", md, re.S)
        cards.append(
            f'<div class="tcard"><div class="tname">{html.escape(title)}</div>'
            f'<p><b>Design</b>{html.escape(sub)}</p>'
            f'<p><b>Why</b>{html.escape(why.group(1)) if why else ""}</p>'
            f'<p><b>Found</b>{html.escape(found.group(1)) if found else ""}</p></div>')
    return "\n".join(cards)


def main():
    summary = json.load(open(os.path.join(ROOT, "results", "summary.json")))
    scores = open(os.path.join(ROOT, "results", "scores.csv")).read().count("\n") - 1
    total_cost = 0.0
    for cfg, tasks in summary.items():
        for t, c in tasks.items():
            if c["cost_usd"]:
                total_cost += c["cost_usd"] * c["n"]
    map_html, floors, sweeps = build_map(summary)
    scatter = build_scatter(sweeps, summary)
    cards = build_cards()
    floor_html = " · ".join(
        f'<b>{html.escape(model_meta(f)["name"])}</b> {cfg.split("@")[1]} '
        f'(${c:.2f}/{d/60:.0f}m)'
        for f, (cfg, c, d) in sorted(
            floors.items(), key=lambda kv: [m["family"] for m in CFG["models"]].index(kv[0])
            if kv[0] in [m["family"] for m in CFG["models"]] else 99))

    def frag(name):
        p = os.path.join(FRAG, name)
        return open(p).read() if os.path.exists(p) else ""

    tpl = open(os.path.join(ROOT, "report", "template.html")).read()
    out = (tpl
           .replace("{{RUN_COUNT}}", str(scores))
           .replace("{{TOTAL_COST}}", f"{total_cost:.0f}")
           .replace("{{DATE}}", CFG.get("dates", ""))
           .replace("{{FLOORS}}", floor_html)
           .replace("{{SCATTER}}", scatter)
           .replace("{{MAP}}", map_html)
           .replace("{{CARDS}}", cards)
           .replace("{{FINDINGS}}", frag("findings.html"))
           .replace("{{METHOD}}", frag("method.html"))
           .replace("{{DECISIONS}}", frag("decisions.html"))
           .replace("{{SCOREBOARD}}", frag("scoreboard.html"))
           .replace("{{LIMITS}}", frag("limits.html")))
    os.makedirs(os.path.join(ROOT, "site"), exist_ok=True)
    dest = os.path.join(ROOT, "site", "report.html")
    open(dest, "w").write(out)
    print(f"wrote {dest} ({len(out)} bytes) — {scores} runs, "
          f"{len(summary)} configs, floors: " +
          ", ".join(f"{f}:{v[0]}" for f, v in floors.items()))


if __name__ == "__main__":
    main()
