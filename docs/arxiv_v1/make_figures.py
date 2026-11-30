"""Figures of the report, drawn from the repository's result files (matplotlib; PDF for LaTeX, PNG for previews).

  fig_overview.pdf   the pipeline: reviews -> items and rubrics -> agent with literature tools -> judge and harness -> results
  fig_conditions.pdf Open and Clean-room means with 95% cluster-bootstrap CIs per agent
  fig_budget.pdf     Clean-room budget sensitivity: 40 -> 80 messages per agent, beside the Open level on the same items
  fig_failures.pdf   failure share by review access (Open) and the direction of the lost certainty wording

Colours: the first slots of the validated reference categorical palette in fixed order (blue, orange, aqua); every
series also has its own marker shape and a direct label, so identity never rests on colour alone. In the overview the
planned physician validation is drawn dashed for the same reason, and its sentence is set in the muted text colour.
Usage (repo root; any environment with matplotlib): python docs/report/make_figures.py
"""
from __future__ import annotations

import json
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Patch  # noqa: E402
from matplotlib.ticker import PercentFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent / "figures"
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, MUTED, GRID = "#1f1f1e", "#6b6b68", "#e3e3e0"
SHORT = {"muse-glimmer:latest": "muse-glimmer", "nemotron-3.5-super:120b": "nemotron-3.5-super",
         "qwen3.8:27b-mlx-bf16": "qwen3.8", "ornith-1.5:35b": "ornith-1.5"}

plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": MUTED, "axes.labelcolor": INK,
                     "xtick.color": MUTED, "ytick.color": MUTED, "axes.linewidth": 0.6, "pdf.fonttype": 42})


def short(model: str) -> str:
    b = re.sub(r"-ctx\d+k$", "", model.split("/", 1)[-1])
    return SHORT.get(b, b)


def load(p: str) -> dict:
    return json.loads((ROOT / p).read_text(encoding="utf-8"))


def save(fig, name: str) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf", bbox_inches="tight")
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight", dpi=200)
    plt.close(fig)


def overview() -> None:
    fig, ax = plt.subplots(figsize=(7.4, 3.306))     # height and y-range shrink together, so the scale is unchanged
    ax.set_xlim(0, 100)
    ax.set_ylim(-8, 43)
    ax.axis("off")

    dashes = (0, (4, 2.5))                           # what is planned and not yet done is drawn dashed

    def box(x, y, w, h, title, body, edge=MUTED, face="#f6f6f4", ls="-"):
        ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.2", lw=0.8, ec=edge, fc=face, ls=ls))
        ax.text(x + w / 2, y + h - 2.2, title, ha="center", va="top", fontsize=7.8, fontweight="bold", color=INK)
        ax.text(x + w / 2, y + h - 6.6, body, ha="center", va="top", fontsize=6.3, color=INK, linespacing=1.35)

    def arrow(x0, y0, x1, y1, color=MUTED, style="-|>"):
        ax.add_patch(FancyArrowPatch((x0, y0), (x1, y1), arrowstyle=style, mutation_scale=9, lw=0.9, color=color))

    box(0.8, 21, 19, 18.5, "Cochrane reviews", "published Jul to Oct 2026\n85 screened, 50 used\n(PubMed, publication\ntype Review)")
    box(23.3, 21, 19, 18.5, "Items", "65 PICO questions\nstructured facts:\ndirection, GRADE,\nestimate, harms, labels")
    box(45.8, 21, 19, 18.5, "Rubrics", "c1-c8 positive criteria\np1-p5 penalties\nempty-answer check\nauthor-drafted (draft-0)")
    box(68.3, 21, 30.9, 18.5, "Agent (Inspect react)", "pubmed_search, pubmed_fetch,\neuropepmc_search, submit\nOpen: no date limit, 3 rollouts\nClean-room: search date,\nreview hidden, 1 rollout",
        edge=BLUE, face="#eef4fc")
    box(68.3, 1, 30.9, 17, "Scoring", "judge of record, one criterion\nper call; p1 by the harness;\ntwo further local judges\nfor agreement",
        edge=BLUE, face="#eef4fc")
    box(36.3, 1, 28.5, 17, "Results", "rubric score, review-cluster CIs\nfamilies, pass^3, audit\nClean-room, budget\nsensitivity")
    box(0.8, 1, 31.5, 17, "Physician validation", "52 answers frozen with hashes\nblind physician grading\nkappa, AC1, macro-F1\n(planned; version 2)",
        edge=ORANGE, face="#fdf0ea", ls=dashes)
    arrow(20.3, 30.2, 23.0, 30.2)
    arrow(42.8, 30.2, 45.5, 30.2)
    arrow(65.3, 30.2, 68.0, 30.2)
    arrow(83.7, 20.7, 83.7, 18.6)
    arrow(67.9, 9.5, 65.2, 9.5)
    # the planned comparison: a dashed arc, with two short solid heads so that the heads stay crisp
    ax.add_patch(FancyArrowPatch((79.2, 0.45), (17.3, 0.45), arrowstyle="-", lw=0.9, color=ORANGE, ls=dashes,
                                 connectionstyle="arc3,rad=-0.08", shrinkA=0, shrinkB=0))
    ax.add_patch(FancyArrowPatch((78.2, 0.33), (80, 0.6), arrowstyle="-|>", mutation_scale=9, lw=0.9, color=ORANGE,
                                 shrinkA=0, shrinkB=0))
    ax.add_patch(FancyArrowPatch((18.3, 0.33), (16.5, 0.6), arrowstyle="-|>", mutation_scale=9, lw=0.9, color=ORANGE,
                                 shrinkA=0, shrinkB=0))
    ax.text(48.2, -6.0, "planned: physicians grade the same 52 answers on the same criteria; agreement with the judges",
            ha="center", va="center", fontsize=6.3, color=MUTED, style="italic")
    ax.text(53, 41.2, "all model inference and grading run locally (US$0); the agent's searches query PubMed and Europe PMC",
            ha="center", va="bottom", fontsize=6.6, color=MUTED, style="italic")
    save(fig, "fig_overview")


def conditions() -> None:
    op, cr = load("results/matrix-open.json"), load("results/matrix-cleanroom.json")
    order = sorted(op["summaries"], key=lambda k: op["summaries"][k]["mean_score"])
    fig, ax = plt.subplots(figsize=(4.6, 2.4))
    for y, k in enumerate(order):
        s = op["summaries"][k]
        c = next(v for v in cr["summaries"].values() if short(v["model"]) == short(k))
        for val, lo_hi, color, marker, dy in ((s["mean_score"], s["ci95"], BLUE, "o", 0.13),
                                              (c["mean_score"], c["ci95"], ORANGE, "s", -0.13)):
            ax.plot(lo_hi, [y + dy] * 2, color=color, lw=1.6, solid_capstyle="round", zorder=2)
            ax.plot([val], [y + dy], marker=marker, ms=6.5, color=color, mec="white", mew=1.2, zorder=3)
    ax.set_yticks(range(len(order)), [short(k) for k in order])
    ax.set_xlim(0, 1.0)
    ax.set_xlabel("Mean rubric score (95% CI)")
    ax.grid(axis="x", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.tick_params(axis="y", length=0)
    low = order[0]
    c_low = next(v for v in cr["summaries"].values() if short(v["model"]) == short(low))
    ax.text(op["summaries"][low]["ci95"][0] - 0.02, 0.13, "Open", color=INK, va="center", ha="right", fontsize=7.2)
    ax.text(c_low["ci95"][1] + 0.02, -0.13, "Clean-room", color=INK, va="center", ha="left", fontsize=7.2)
    handles = [plt.Line2D([], [], color=BLUE, marker="o", lw=1.6, ms=6, mec="white", label="Open"),
               plt.Line2D([], [], color=ORANGE, marker="s", lw=1.6, ms=6, mec="white", label="Clean-room")]
    ax.legend(handles=handles, loc="lower left", frameon=False, fontsize=7.2, ncol=2, bbox_to_anchor=(0, -0.42))
    save(fig, "fig_conditions")


def budget() -> None:
    bud = load("results/cleanroom_budget.json")
    cr = load("results/matrix-cleanroom.json")
    nem = next(v for v in cr["summaries"].values() if short(v["model"]) == "nemotron-3.5-super")
    nem_mean = sum(nem["item_means"][i] for i in bud["items"]) / len(bud["items"])
    agents = sorted(bud["agents"], key=lambda a: -bud["agents"][a]["mean_new"])
    colors = {a: c for a, c in zip(agents, (BLUE, ORANGE, AQUA))}
    markers = {a: m for a, m in zip(agents, ("o", "s", "D"))}
    fig, ax = plt.subplots(figsize=(4.6, 2.9))
    xs = [0, 1, 2]
    for a in agents:
        s = bud["agents"][a]
        col, mk = colors[a], markers[a]
        ax.plot(xs[:2], [s["mean_base"], s["mean_new"]], color=col, lw=1.8, zorder=2)
        ax.plot(xs[1:], [s["mean_new"], s["open_mean_same_items"]], color=col, lw=1.0, ls=(0, (2, 2)), zorder=1)
        for x, v in zip(xs, (s["mean_base"], s["mean_new"], s["open_mean_same_items"])):
            ax.plot([x], [v], marker=mk, ms=6.5, color=col, zorder=3,
                    mfc=col if x < 2 else "white", mec="white" if x < 2 else col, mew=1.2 if x < 2 else 1.4)
        ax.text(-0.08, s["mean_base"], SHORT.get(a, a), ha="right", va="center", fontsize=7.2, color=INK)
    handles = [plt.Line2D([], [], color=colors[a], marker=markers[a], lw=1.8, ms=6, mec="white", label=SHORT.get(a, a)) for a in agents]
    ax.legend(handles=handles, loc="upper left", frameon=False, fontsize=7, handlelength=2.2)
    ax.axhline(nem_mean, color=MUTED, lw=0.9, ls=(0, (4, 3)), zorder=0)
    ax.text(2.12, nem_mean + 0.012, f"nemotron-3.5-super\nat 40 messages ({nem_mean:.2f})", fontsize=6.6, color=MUTED, va="bottom")
    ax.set_xticks(xs, ["40 messages\n(main run)", "80 messages\n(sensitivity run)", "Open condition\n(same items)"])
    ax.set_xlim(-0.98, 2.95)
    ax.set_ylim(0, 1.0)
    ax.set_ylabel(f"Mean rubric score, {len(bud['items'])} items")
    ax.grid(axis="y", color=GRID, lw=0.6)
    ax.set_axisbelow(True)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    save(fig, "fig_budget")


def failures() -> None:
    """Two panels from results/failure_taxonomy.json: A, share of answered Open rollouts below 0.6 by review access (one
    series, one hue, values at the bar tips); B, direction of the lost certainty wording as a 100% stacked bar per group
    (stronger: orange, weaker: blue, hedged otherwise or at the level: neutral), white gaps between segments, legend below."""
    ft = load("results/failure_taxonomy.json")
    acc = ft["census"]["review_access_open"]
    wc = ft["wording_census"]
    neutral = "#c9c9c5"
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.2, 2.75), gridspec_kw={"width_ratios": [1.0, 1.35], "wspace": 0.55})
    groups = [("read", "Read the review"), ("retrieved_not_read", "Retrieved, not read"), ("never_retrieved", "Never retrieved")]
    ys = list(range(len(groups)))
    shares = [acc[g]["failed_share"] for g, _ in groups]
    ax1.barh(ys, shares, height=0.52, color=BLUE, zorder=2)
    for y, (g, _) in zip(ys, groups):
        ax1.text(shares[y] + 0.012, y, f"{acc[g]['failed']} of {acc[g]['n']}  ({shares[y]:.1%})", va="center", fontsize=7, color=INK)
    ax1.set_yticks(ys, [lab for _, lab in groups])
    ax1.invert_yaxis()
    ax1.set_xlim(0, 0.52)
    ax1.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax1.set_xlabel("Answered Open rollouts scoring below 0.6", fontsize=7.5)
    ax1.set_title("A. Failure by review access", loc="left", fontsize=8.5, color=INK)
    rows = [("All answers", wc["all"]), ("Open", wc["by_condition"]["open"]), ("Open, read the review", wc["open_by_review_access"]["read"]),
            ("Open, did not read it", wc["open_by_review_access"]["not_read"]), ("Clean-room", wc["by_condition"]["cleanroom"])]
    for i, (name, d) in enumerate(rows):
        n = sum(d.values())
        parts = [(d["S"] / n, ORANGE, "white"), (d["W"] / n, BLUE, "white"), ((d["H"] + d["M"] + d["U"]) / n, neutral, INK)]
        left = 0.0
        for val, col, ink in parts:
            ax2.barh(i, val, left=left, height=0.52, color=col, edgecolor="white", linewidth=1.4, zorder=2)
            if val >= 0.13:
                ax2.text(left + val / 2, i, f"{val:.0%}", ha="center", va="center", fontsize=7, color=ink)
            left += val
        ax2.text(1.02, i, f"n = {n}", va="center", fontsize=6.8, color=MUTED)
    ax2.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax2.invert_yaxis()
    ax2.set_xlim(0, 1.0)
    ax2.xaxis.set_major_formatter(PercentFormatter(1.0, decimals=0))
    ax2.set_xlabel("Answered rollouts that lost c4", fontsize=7.5)
    ax2.set_title("B. Direction of the lost certainty wording", loc="left", fontsize=8.5, color=INK)
    handles = [Patch(facecolor=ORANGE, label="Stronger than the certainty allows"), Patch(facecolor=BLUE, label="Weaker"),
               Patch(facecolor=neutral, label="Hedged in other words, or at the level called for")]
    ax2.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.42, -0.30), ncol=3, frameon=False, fontsize=6.6, handlelength=1.2, columnspacing=1.2)
    for ax in (ax1, ax2):
        ax.grid(axis="x", color=GRID, lw=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(axis="y", length=0, labelsize=7.2, labelcolor=INK)
        ax.tick_params(axis="x", labelsize=7)
        for side in ("top", "right", "left"):
            ax.spines[side].set_visible(False)
    save(fig, "fig_failures")


if __name__ == "__main__":
    overview()
    conditions()
    budget()
    failures()
    print(f"wrote {', '.join(sorted(p.name for p in OUT.glob('*.pdf')))} into {OUT.relative_to(ROOT)}")
