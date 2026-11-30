"""Render the submitted application-finish scatter figure."""
from __future__ import annotations

import gzip
import json
from pathlib import Path

import matplotlib as mpl
import matplotlib.pyplot as plt
import matplotlib.ticker as ticker
import numpy as np

# Paper palette (matches main.tex: cesblue, cesgreen, cesorange + neutral gray/crimson)
CES_BLUE = "#205493"
CES_GREEN = "#2E744E"
CES_ORANGE = "#B4521B"
OCC_TEAL = "#2B8CBE"
EXEC_GRAY = "#8C96A0"
PASS_BAND = "#DCE8F4"
ALERT_RED = "#B22222"
DARK_TEXT = "#1E293B"
GRID_COLOR = "#CBD5E1"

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
            "legend.fontsize": 7.6,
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


def make_scatter_figure(evidence: Path, output: Path) -> None:
    """2x2 single-column scatter plot (Elsevier 5p column width ~3.48 in):
    Shows the four workloads (Image, Scalar, Compression, Object retrieval [repl.]),
    each with all 90 held-out traces for server sojourn time S_i = f_i - a_i
    colored/shaped by W = 1, 2, 4, the y = x identity line, and the shaded
    +/- max(200 us, 20% observed) acceptance band.
    """
    scatter_cohorts = [
        ("Image (1024×1024)", evidence / "image/scores.json.gz"),
        ("Scalar (32 KiB)", evidence / "scalar/scores.json.gz"),
        ("Compression (1 MiB)", evidence / "compression/scores.json.gz"),
        ("Object retrieval", evidence / "object-retrieval/scores.json.gz"),
    ]

    fig, axes = plt.subplots(2, 2, figsize=(3.48, 3.85), dpi=300)
    flat_axes = axes.ravel()

    worker_styles = {
        1: ("o", CES_BLUE, "1 worker"),
        2: ("s", CES_GREEN, "2 workers"),
        4: ("^", CES_ORANGE, "4 workers"),
    }

    for idx, (title_label, trace_path) in enumerate(scatter_cohorts):
        ax = flat_axes[idx]
        data = json.loads(gzip.decompress(trace_path.read_bytes()))
        cases = data["cases"]

        obs_all = np.array([c["checks"]["sojourn_q90"]["observedSeconds"] * 1e3 for c in cases])
        pred_all = np.array([c["checks"]["sojourn_q90"]["predictedSeconds"] * 1e3 for c in cases])

        lo = 0.0
        hi = max(obs_all.max(), pred_all.max()) * 1.10
        xs = np.linspace(lo, hi, 300)
        tol = np.maximum(0.2, 0.20 * xs)  # 200 us = 0.2 ms

        ax.fill_between(
            xs, np.maximum(0.0, xs - tol), xs + tol,
            color=PASS_BAND, alpha=0.85, zorder=1,
        )
        ax.plot(xs, xs, color="#334155", linestyle="--", linewidth=0.75, zorder=2)

        for w in (1, 2, 4):
            sub = [c for c in cases if c["plan"]["workers"] == w]
            ox = np.array([c["checks"]["sojourn_q90"]["observedSeconds"] * 1e3 for c in sub])
            py = np.array([c["checks"]["sojourn_q90"]["predictedSeconds"] * 1e3 for c in sub])
            marker, color, _ = worker_styles[w]
            ax.scatter(
                ox, py, s=11, marker=marker, color=color,
                edgecolors="white", linewidths=0.25, alpha=0.88, zorder=4,
            )

        p90_passes = sum(1 for c in cases if c["checks"]["sojourn_q90"]["passed"])
        mean_passes = sum(1 for c in cases if c["checks"]["sojourn_mean"]["passed"])
        ax.set_xlim(lo, hi)
        ax.set_ylim(lo, hi)
        ax.set_aspect("equal", adjustable="box")
        ax.xaxis.set_major_locator(ticker.MaxNLocator(nbins=4, integer=True))
        ax.yaxis.set_major_locator(ticker.MaxNLocator(nbins=4, integer=True))
        ax.tick_params(labelsize=6.8, pad=2)
        ax.set_title(title_label, fontsize=7.6, pad=3)
        ax.grid(color=GRID_COLOR, linewidth=0.4, linestyle=":", zorder=0)
        ax.spines["top"].set_visible(False)
        ax.spines["right"].set_visible(False)

        ax.text(
            0.04, 0.95,
            f"p90: {p90_passes}/90\nmean: {mean_passes}/90",
            transform=ax.transAxes,
            ha="left",
            va="top",
            fontsize=6.0,
            color=DARK_TEXT,
            bbox=dict(boxstyle="round,pad=0.20", facecolor="#EDF7ED", edgecolor=CES_GREEN, linewidth=0.5),
            zorder=6,
        )

    fig.supxlabel("Physical observed sojourn p90 (ms)", fontsize=7.8, y=0.118)
    fig.supylabel("CES predicted sojourn p90 (ms)", fontsize=7.8, x=0.015)

    legend_handles = [
        mpl.lines.Line2D([], [], marker=m, color="w", markerfacecolor=c, markeredgecolor="white",
                         markersize=5.0, label=lbl)
        for m, c, lbl in worker_styles.values()
    ]
    legend_handles.extend(
        [
            mpl.lines.Line2D([], [], color="#334155", linestyle="--", linewidth=0.8,
                             label="Identity ($y = x$)"),
            mpl.patches.Patch(facecolor=PASS_BAND, edgecolor="#94A3B8", linewidth=0.5,
                              label=r"$\pm\max(200\,\mu\mathrm{s},\,0.20\,y)$"),
        ]
    )

    fig.legend(
        handles=legend_handles,
        loc="lower center",
        ncol=3,
        frameon=True,
        facecolor="#F8FAFC",
        edgecolor="#CBD5E1",
        fontsize=6.3,
        bbox_to_anchor=(0.54, 0.015),
        columnspacing=0.8,
        handlelength=1.3,
        handletextpad=0.35,
        borderpad=0.38,
    )

    fig.subplots_adjust(left=0.145, right=0.975, top=0.935, bottom=0.195, hspace=0.33, wspace=0.22)
    for ext in ("pdf", "png"):
        out = output / f"rq1_server_timing_scatter.{ext}"
        fig.savefig(out, dpi=300)
    plt.close(fig)
