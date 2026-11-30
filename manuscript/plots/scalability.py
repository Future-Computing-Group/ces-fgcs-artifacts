r"""Generate two separate single-column RQ3 wall-clock comparison figures.

Outputs (saved to FGCS__CES_Continuum_Ecosystem_Simulator/rq3-scalability-comparison/):
  1. rq3_ces_vs_pureedgesim.{pdf,png}   -- CES vs. PureEdgeSim (Java 17)
  2. rq3_ces_vs_edgecloudsim.{pdf,png}  -- CES vs. EdgeCloudSim (Java 21)

Sized cleanly for a single column (\columnwidth = 3.5 in) in two-column elsarticle (5p).
"""

from __future__ import annotations

import math
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.ticker import FuncFormatter, LogLocator, NullLocator

CES_BLUE = "#205493"
CES_GREEN = "#2E744E"
CES_ORANGE = "#B4521B"
DARK_TEXT = "#1E293B"
GRID_COLOR = "#CBD5E1"

DEVICES = (1000, 5000, 10000, 20000, 30000)


def configure_style() -> None:
    mpl.rcParams.update(
        {
            "font.family": "serif",
            "font.serif": ["Times New Roman", "Times", "DejaVu Serif"],
            "mathtext.fontset": "stix",
            "font.size": 8.5,
            "axes.titlesize": 9.0,
            "axes.titleweight": "bold",
            "axes.labelsize": 8.5,
            "xtick.labelsize": 7.8,
            "ytick.labelsize": 7.8,
            "legend.fontsize": 7.8,
            "axes.edgecolor": "#475569",
            "axes.linewidth": 0.7,
            "xtick.major.width": 0.6,
            "ytick.major.width": 0.6,
            "pdf.fonttype": 42,
            "ps.fonttype": 42,
            "savefig.bbox": "tight",
            "savefig.pad_inches": 0.04,
        }
    )


def make_single_figure(
    data: dict[int, tuple[tuple[float, float, float], tuple[float, float, float]]],
    *,
    baseline_name: str,
    baseline_color: str,
    baseline_marker: str,
    title: str,
    output: Path,
    filename_stem: str,
    y_top: float,
) -> None:
    devs = sorted(data.keys())
    xs = [n / 1000 for n in devs]

    ces_stats = [data[n][0] for n in devs]
    oth_stats = [data[n][1] for n in devs]

    fig, ax = plt.subplots(figsize=(3.50, 2.35), dpi=300)
    fig.subplots_adjust(left=0.18, right=0.97, top=0.87, bottom=0.19)

    ax.errorbar(
        xs,
        [s[0] for s in oth_stats],
        yerr=[[s[0] - s[1] for s in oth_stats], [s[2] - s[0] for s in oth_stats]],
        color=baseline_color,
        marker=baseline_marker,
        linestyle="--",
        linewidth=1.45,
        markersize=5.0,
        markeredgecolor="white",
        markeredgewidth=0.45,
        elinewidth=0.9,
        capsize=2.4,
        label=baseline_name,
        zorder=4,
    )
    ax.errorbar(
        xs,
        [s[0] for s in ces_stats],
        yerr=[[s[0] - s[1] for s in ces_stats], [s[2] - s[0] for s in ces_stats]],
        color=CES_BLUE,
        marker="o",
        linestyle="-",
        linewidth=1.45,
        markersize=5.0,
        markeredgecolor="white",
        markeredgewidth=0.45,
        elinewidth=0.9,
        capsize=2.4,
        label="CES",
        zorder=5,
    )

    ax.set_title(title, pad=6, color=DARK_TEXT)
    ax.set_xlabel("Number of simulated devices")
    ax.set_ylabel("Total wall-clock time (s, log)")
    ax.set_yscale("log")
    ax.set_ylim(1.5, y_top)
    ax.set_xlim(-0.5, 31.8)
    ax.set_xticks([1, 5, 10, 20, 30])
    ax.set_xticklabels(["1k", "5k", "10k", "20k", "30k"])
    ax.yaxis.set_major_locator(LogLocator(base=10, numticks=8))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{int(v):,}" if v >= 1 else f"{v:g}"))
    ax.yaxis.set_minor_locator(NullLocator())
    ax.grid(axis="y", linestyle=":", linewidth=0.55, color=GRID_COLOR, zorder=0)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)

    ax.legend(
        loc="lower right",
        frameon=True,
        facecolor="#F8FAFC",
        edgecolor="#CBD5E1",
        handlelength=1.8,
        handletextpad=0.5,
    )


    for ext in ("pdf", "png"):
        fig.savefig(output / f"{filename_stem}.{ext}", dpi=300)
    plt.close(fig)


def render(pe: dict, ec: dict, output: Path) -> None:
    mpl.rcdefaults()
    configure_style()

    def axis_limit(points: dict) -> float:
        largest = max(baseline[2] for _, baseline in points.values())
        return 10 ** math.ceil(math.log10(largest * 1.3))

    make_single_figure(
        pe,
        baseline_name="PureEdgeSim",
        baseline_color=CES_ORANGE,
        baseline_marker="s",
        title="CES vs. PureEdgeSim (Java 17)",
        output=output,
        filename_stem="rq3_ces_vs_pureedgesim",
        y_top=axis_limit(pe),
    )
    make_single_figure(
        ec,
        baseline_name="EdgeCloudSim",
        baseline_color=CES_GREEN,
        baseline_marker="^",
        title="CES vs. EdgeCloudSim (Java 21)",
        output=output,
        filename_stem="rq3_ces_vs_edgecloudsim",
        y_top=axis_limit(ec),
    )
