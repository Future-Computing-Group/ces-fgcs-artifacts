"""Render the RQ1 object-retrieval percentiles and burst spread as two journal-column figures."""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path
from statistics import median
from typing import Any

import matplotlib as mpl
mpl.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.container import BarContainer
from matplotlib.figure import Figure
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

COLUMN = 252 / 72.27  # elsarticle 5p uses 252 TeX points per column.
CES_BLUE, CES_GREEN, CES_ORANGE = "#205493", "#2E744E", "#B4521B"
DARK_TEXT, PASS_BAND, GRID_COLOR = "#1E293B", "#DCE8F4", "#CBD5E1"
WORKERS = {1: (CES_BLUE, "o"), 2: (CES_GREEN, "s"), 4: ("#755485", "^")}
Json = dict[str, Any]


def configure_style() -> None:
    mpl.rcParams.update({
        "font.family": "serif", "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
        "mathtext.fontset": "stix", "font.size": 8, "axes.labelsize": 8, "xtick.labelsize": 7,
        "ytick.labelsize": 7, "legend.fontsize": 7.5, "text.color": DARK_TEXT,
        "axes.labelcolor": DARK_TEXT, "axes.edgecolor": "#475569", "axes.linewidth": .65,
        "axes.spines.right": False, "axes.spines.top": False,
        "xtick.major.width": .55, "ytick.major.width": .55, "xtick.major.size": 2.5, "ytick.major.size": 2.5,
        "pdf.fonttype": 42, "savefig.bbox": None,
    })


def percentile_figure(cohorts: dict[int, list[Json]]) -> Figure:
    fig, axes = plt.subplots(1, 2, sharey=True, figsize=(COLUMN, 2.35))
    fig.subplots_adjust(left=.153, right=.972, bottom=.326, top=.858, wspace=.14)
    x = np.linspace(0, 400, 401)
    for ax, q, letter, floor, fraction in zip(axes, (50, 90), ("A", "B"), (30, 75), (.2, .3), strict=True):
        tolerance = np.maximum(floor, fraction * x)
        ax.fill_between(x, x - tolerance, x + tolerance, color=PASS_BAND, zorder=0)
        ax.plot([0, 400], [0, 400], color="#334155", ls="--", lw=.8, zorder=2)
        errors = []
        for w, cases in cohorts.items():
            color, marker = WORKERS[w]
            cells = [c["endToEnd"][f"q{q}"] for c in cases]
            observed = [1000 * cell["physicalSeconds"] for cell in cells]
            predicted = [1000 * cell["simulatedSeconds"] for cell in cells]
            ax.scatter(observed, predicted, s=12, color=color, marker=marker, edgecolors="white",
                       linewidths=.35, zorder=3)
            errors.append(median(1000 * cell["absoluteErrorSeconds"] for cell in cells))
        ax.set(xlim=(0, 400), ylim=(0, 400), xticks=[0, 100, 200, 300, 400], yticks=[0, 100, 200, 300, 400])
        ax.set_aspect("equal", adjustable="box")
        ax.tick_params(pad=2)
        ax.grid(lw=.42, ls=":", color=GRID_COLOR)
        ax.set_title(f"{letter}   End-to-end p{q}", fontsize=8.8, fontweight="bold", pad=13)
        precision = 1 if q == 50 else 2
        ax.text(.5, 1.025, f"Med. abs. error {min(errors):.{precision}f}–{max(errors):.{precision}f} ms",
                transform=ax.transAxes, fontsize=6.8, ha="center", va="bottom")
    axes[0].set_ylabel("CES prediction, ms", labelpad=2)
    fig.text(.56, .222, "Measured end-to-end latency, ms", ha="center", va="center")
    arms = [Line2D([], [], marker=m, ls="none", color=c, markersize=4.1,
                   label=f"{w} worker" if w == 1 else f"{w} workers") for w, (c, m) in WORKERS.items()]
    fig.legend(handles=arms, loc="center", bbox_to_anchor=(.52, .139), ncol=3, frameon=False,
               columnspacing=1.4, handlelength=1, handletextpad=.35)
    guides = [Line2D([], [], ls="--", lw=.85, color="#334155", label="Identity"),
              Patch(facecolor=PASS_BAND, edgecolor="#94A3B8", linewidth=.4, label="Tolerance band")]
    fig.legend(handles=guides, loc="center", bbox_to_anchor=(.52, .057), ncol=2, frameon=False,
               columnspacing=1.5, handlelength=1.55, handletextpad=.5)
    return fig


def bar_labels(ax: Axes, bars: BarContainer, color: str) -> None:
    # The ledgers record seconds to twelve decimal places. Remove binary noise before rounding half-up.
    labels = [str(Decimal(f"{bar.get_height():.9f}").quantize(Decimal(".1"), rounding=ROUND_HALF_UP))
              for bar in bars]
    ax.bar_label(bars, labels=labels, padding=2, fontsize=7, color=color)


def plot_equal_sharing(ax: Axes, positions: np.ndarray, values: list[float], width: float) -> BarContainer:
    bars = ax.bar(positions, values, width, color=CES_ORANGE, edgecolor="white", linewidth=.4,
                  zorder=3, label="Equal sharing")
    bar_labels(ax, bars, CES_ORANGE)
    return bars


def spread_figure(evidence: Json) -> Figure:
    fig, ax = plt.subplots(figsize=(COLUMN, 2.28))
    fig.subplots_adjust(left=.155, right=.982, bottom=.24, top=.865)
    groups = [evidence["cohorts"][f"retrieval-{w}"]["spreadMs"] for w in WORKERS]
    positions, width = np.arange(3), .265
    for key, offset, color, label in (("physical", -width, DARK_TEXT, "Measured"),
                                      ("weighted", 0, CES_BLUE, "CES weighted")):
        bars = ax.bar(positions + offset, [g[key] for g in groups], width=width, label=label,
                      color=color, edgecolor="white", linewidth=.4, zorder=3)
        bar_labels(ax, bars, color)
    plot_equal_sharing(ax, positions + width, [g["equal"] for g in groups], width)
    ax.set(xlim=(-.52, 2.52), ylim=(0, 190), yticks=[0, 50, 100, 150],
           ylabel="First-to-last spread, ms")
    ax.set_xticks(positions, ["1 worker", "2 workers", "4 workers"])
    ax.tick_params(axis="x", length=0, pad=4, labelsize=8)
    ax.grid(axis="y", ls=":", lw=.5, color=GRID_COLOR)
    ax.set_title("Simultaneous 4-flow spread", fontsize=9, fontweight="bold", pad=5)
    fig.legend(loc="center", bbox_to_anchor=(.52, .071), ncol=3, frameon=False,
               columnspacing=1.1, handlelength=1.05, handletextpad=.4)
    return fig


def save(fig: Figure, name: str, output: Path) -> None:
    for ext in ("pdf", "png"):
        fig.savefig(output / f"rq1_network_retrieval_{name}.{ext}", dpi=300, facecolor="white")
    plt.close(fig)
