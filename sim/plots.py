"""Figures for the synthetic federation results.

Reads sim/results/rescore.json (scores) and sim/out/log-batch1.txt (batch-1
token use, which batch 1 did not record per run), writes PNGs to
sim/results/figures/.

    python sim/plots.py
"""
from __future__ import annotations

import ast
import json
import re
import statistics as st
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
FIG = RES / "figures"

# Categorical slots 1-2 of the dataviz reference palette (validated light mode).
# The orange is below 3:1 on white, so every series is also direct-labelled and
# has its own marker shape.
HUB, PAIR = "#257de0", "#f47230"
INK, INK2, GRID = "#1f1f1f", "#6b6b6b", "#e7e7e7"
FAIR = "#00b894"  # slot 3, also below 3:1: direct-labelled, own marker
JAMMED = "run-204"
MODES = {"hub": ("Shared index", HUB, "o"), "pairwise": ("Pairwise", PAIR, "s"),
         "pairwise-fair": ("Pairwise, larger replies + review cap", FAIR, "D")}

plt.rcParams.update({
    "font.family": ["Arial", "DejaVu Sans"], "font.size": 12, "text.color": INK,
    "axes.edgecolor": INK2, "axes.labelcolor": INK, "axes.linewidth": 0.8,
    "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False,
    "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.8, "axes.axisbelow": True, "figure.dpi": 100,
    "savefig.dpi": 200, "savefig.bbox": "tight", "legend.frameon": False,
})


def batch1_tokens() -> dict[int, int]:
    """Per-run input tokens for batch 1, from the cumulative ledger lines in its log."""
    log = HERE / "out" / "log-batch1.txt"
    if not log.exists():
        return {}
    marks = []
    for line in log.read_text(encoding="utf-8").splitlines():
        m = re.search(r"run seed (\d+): ledger (\{.*\})", line)
        if m:
            marks.append((int(m.group(1)), ast.literal_eval(m.group(2))["input"]))
        m = re.search(r"finished: .*ledger (\{.*\})", line)
        if m:
            marks.append((None, ast.literal_eval(m.group(1))["input"]))
    return {s: nxt - cur for (s, cur), (_, nxt) in zip(marks, marks[1:]) if s is not None}


def runs() -> list[dict]:
    rs = json.loads((RES / "rescore.json").read_text(encoding="utf-8"))
    b1 = batch1_tokens()
    for r in rs:
        if r["tokens_input"] is None and r["seed"] in b1:
            r["tokens_input"] = b1[r["seed"]]
    # Run 204 jammed because of the harness (truncated replies, no review cap), not the
    # design; the pairwise-fair runs at the same size replace it as the pairwise point.
    rs = [r for r in rs if r["run"] != JAMMED]
    for r in rs:
        if r["mode"] == "pairwise-fair":
            r["mode"] = "pairwise"
    return rs


def by_mode(rs, key):
    """{mode: [(n_brains, mean value over runs of that size), ...]} sorted by size."""
    out = {}
    for mode in MODES:
        if not any(r["mode"] == mode for r in rs):
            continue
        sizes = sorted({r["n_brains"] for r in rs if r["mode"] == mode and r[key] is not None})
        out[mode] = [(n, st.mean(r[key] for r in rs if r["mode"] == mode and r["n_brains"] == n and r[key] is not None))
                     for n in sizes]
    return out


def scatter_runs(ax, rs, key, scale=1.0):
    for mode, (_, col, mk) in MODES.items():
        pts = [(r["n_brains"], r[key] * scale) for r in rs if r["mode"] == mode and r[key] is not None]
        if not pts:
            continue
        ax.scatter(*zip(*pts), s=36, color=col, marker=mk, alpha=0.35, linewidths=0, zorder=2)


def lines(ax, rs, key, scale=1.0, label_at_end=True):
    for mode, pts in by_mode(rs, key).items():
        name, col, mk = MODES[mode]
        x, y = zip(*pts)
        y = [v * scale for v in y]
        ax.plot(x, y, color=col, lw=2, marker=mk, ms=8, mec="white", mew=2, zorder=3)
        if label_at_end:
            ax.annotate(name, (x[-1], y[-1]), xytext=(8, 0), textcoords="offset points",
                        va="center", color=INK, fontsize=12, fontweight="bold")


def fig_tokens(rs):
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    scatter_runs(ax, rs, "tokens_input", 1e-6)
    lines(ax, rs, "tokens_input", 1e-6)
    ax.set_xlabel("Brains in the lab")
    ax.set_ylabel("Model input tokens per run (millions)")
    ax.set_xlim(0, 46)
    ax.set_ylim(0, None)
    ax.set_title("Agreeing on a shared vocabulary: cost as the lab grows", loc="left", fontweight="bold")
    fig.text(0.01, -0.07, "Dots: individual runs; lines: mean per size. Every brain has its own vocabulary for the same "
             "measurements.\nPairwise at 4-8 brains is batch 1 (earlier world builder); at 12 brains it ran with "
             "6,000-token replies and a 12-proposal review cap.", color=INK2, fontsize=10)
    return fig


def fig_recall(rs):
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.4), sharey=True)
    for ax, key, title in [(axes[0], "closure_recall", "All true matches found"),
                           (axes[1], "newcomer_closure_recall", "Matches found for the late joiner")]:
        scatter_runs(ax, rs, key, 100)
        lines(ax, rs, key, 100, label_at_end=False)
        ax.set_title(title, loc="left", fontweight="bold")
        ax.set_xlabel("Brains in the lab")
        ax.set_xlim(0, 44)
        ax.set_ylim(-3, 103)
    axes[0].set_ylabel("Share found (%)")
    # direct labels, placed clear of the data
    axes[0].annotate("Shared index", (32, 87), xytext=(0, -16), textcoords="offset points", ha="center",
                     va="top", color=INK, fontweight="bold")
    axes[0].annotate("Pairwise", (6, 90), xytext=(0, -26), textcoords="offset points", ha="center",
                     va="top", color=INK, fontweight="bold")

    def prec(mode):
        v = [r["closure_precision"] * 100 for r in rs if r["mode"] == mode]
        return f"{min(v):.0f}-{max(v):.0f}%"
    fig.text(0.01, -0.08, "Counts matches implied through chains (A~B and B~C give A~C). Correct among implied matches: "
             f"shared index {prec('hub')}, pairwise {prec('pairwise')}.\n"
             "Pairwise at 4-8 brains is batch 1 (earlier world builder); at 12 brains it ran with 6,000-token replies "
             "and a 12-proposal review cap.", color=INK2, fontsize=10)
    return fig


def fig_federated(rs):
    groups = [("Each brain\nalone", "local_mae_mean"), ("Federated\n(shared weights,\nno shared rows)", "fed_codex_mae"),
              ("All rows pooled\n(not allowed)", "pooled_mae")]
    fig, ax = plt.subplots(figsize=(7.5, 4.6))
    for i, (_, k) in enumerate(groups):
        vals = [r["fed"][k] for r in rs if r["fed"].get(k) is not None]
        m = st.mean(vals)
        ax.bar(i, m, width=0.55, color=HUB if i == 1 else "#b6d5f8", zorder=2)
        jitter = [((j % 7) - 3) * 0.035 for j in range(len(vals))]
        ax.scatter([i + d for d in jitter], vals, s=14, color=INK2, alpha=0.6, linewidths=0, zorder=3)
        ax.text(i, 0.12, f"{m:.2f}", ha="center", va="bottom", fontsize=14, fontweight="bold",
                color="white" if i == 1 else INK, zorder=4)
    ax.set_xticks(range(len(groups)), [g for g, _ in groups])
    ax.grid(axis="x", visible=False)
    ax.set_ylabel("Error predicting mouse age (months)")
    ax.set_ylim(0, 2.6)
    ax.set_title("Training across brains without sharing data", loc="left", fontweight="bold")
    fig.text(0.01, -0.13, f"Bars: mean over {len(rs)} runs; dots: individual runs. Mean absolute error on each brain's "
             "held-out mice; lower is better.\nColumns aligned by the negotiated vocabulary. "
             "Guessing the mean age gives about 6.5 months.", color=INK2, fontsize=10)
    return fig


def main() -> None:
    FIG.mkdir(parents=True, exist_ok=True)
    rs = runs()
    for name, make in [("tokens-vs-brains", fig_tokens), ("recall-vs-brains", fig_recall),
                       ("federated-error", fig_federated)]:
        fig = make(rs)
        fig.savefig(FIG / f"{name}.png", facecolor="white")
        plt.close(fig)
        print("wrote", (FIG / f"{name}.png").relative_to(HERE.parent))


if __name__ == "__main__":
    main()
