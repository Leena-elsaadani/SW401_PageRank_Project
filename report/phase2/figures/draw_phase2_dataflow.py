#!/usr/bin/env python3
"""Build the Phase 2 PageRank architecture diagram as SVG and PNG."""

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch, Polygon


HERE = Path(__file__).resolve().parent
PNG_OUT = HERE / "phase2_dataflow.png"
SVG_OUT = HERE / "phase2_dataflow.svg"

NAVY = "#17324d"
BLUE = "#e9f2fa"
BLUE_EDGE = "#3979a8"
GREEN = "#e8f3e8"
GREEN_EDGE = "#628b62"
PURPLE = "#f1ecfa"
PURPLE_EDGE = "#8066a5"
AMBER = "#fff4df"
AMBER_EDGE = "#bd8730"
LINE = "#52697e"


def rounded_box(ax, x, y, width, height, title, body, fill, edge, fontsize=10.5):
    patch = FancyBboxPatch(
        (x, y), width, height,
        boxstyle="round,pad=0.03,rounding_size=0.12",
        linewidth=1.5,
        edgecolor=edge,
        facecolor=fill,
    )
    ax.add_patch(patch)
    if title:
        ax.text(x + width / 2, y + height * 0.68, title,
                ha="center", va="center", fontsize=fontsize,
                weight="bold", color=NAVY)
        ax.text(x + width / 2, y + height * 0.35, body,
                ha="center", va="center", fontsize=fontsize - 1,
                color=NAVY, linespacing=1.25)
    else:
        ax.text(x + width / 2, y + height / 2, body,
                ha="center", va="center", fontsize=fontsize,
                color=NAVY, linespacing=1.25)


def arrow(ax, start, end, *, color=LINE, style="-", label=None, label_xy=None,
          connection="arc3,rad=0"):
    ax.add_patch(FancyArrowPatch(
        start, end, arrowstyle="-|>", mutation_scale=14,
        linewidth=1.4, color=color, linestyle=style,
        connectionstyle=connection, shrinkA=2, shrinkB=2,
    ))
    if label and label_xy:
        ax.text(*label_xy, label, ha="center", va="center", fontsize=8.5,
                color=NAVY, bbox={"facecolor": "white", "edgecolor": "none", "pad": 2})


def main():
    fig, ax = plt.subplots(figsize=(16, 9), facecolor="white")
    ax.set_xlim(0, 16)
    ax.set_ylim(0, 9)
    ax.axis("off")
    ax.text(8, 8.68, "Phase 2 MPI PageRank: partitioning and iteration data flow",
            ha="center", va="center", fontsize=18, weight="bold", color=NAVY)

    # Input and local partition preparation.
    rounded_box(ax, 0.35, 6.75, 2.0, 1.0, "Input graph",
                "directed edge list\nsource → destination", BLUE, BLUE_EDGE)
    rounded_box(ax, 2.8, 6.75, 2.7, 1.0, "Replicated load",
                "each MPI rank reads the\ncomplete graph; no scatter", AMBER, AMBER_EDGE)
    arrow(ax, (2.35, 7.25), (2.8, 7.25))

    # One partition per process. Global IDs remain in the CSR source columns.
    outer = FancyBboxPatch((5.95, 6.22), 5.85, 1.94,
                           boxstyle="round,pad=0.04,rounding_size=0.12",
                           linewidth=1.5, edgecolor=GREEN_EDGE, facecolor="#f7fbf7")
    ax.add_patch(outer)
    ax.text(8.875, 7.9,
            "BuildPartition: contiguous vertex ranges\nlocal incoming-edge CSR rows per rank",
            ha="center", va="center", fontsize=9.2, weight="bold", color=NAVY,
            linespacing=1.05)
    rank_cards = [
        (6.15, "Rank 0", "[start₀,end₀)\nlocal rows + out-degree\nunique remote ghosts"),
        (8.02, "Rank 1", "[start₁,end₁)\nlocal rows + out-degree\nunique remote ghosts"),
        (9.89, "… Rank r …", "[startᵣ,endᵣ)\nlocal rows + out-degree\nunique remote ghosts"),
    ]
    for x, title, body in rank_cards:
        rounded_box(ax, x, 6.42, 1.7, 0.94, title, body,
                    BLUE, BLUE_EDGE, fontsize=8.4)
    arrow(ax, (5.5, 7.25), (5.95, 7.25))

    rounded_box(ax, 12.2, 6.75, 3.45, 1.0, "One-time ghost plan",
                "MPI_Alltoall counts; MPI_Alltoallv IDs\nmap local / ghost source slots", PURPLE, PURPLE_EDGE)
    arrow(ax, (11.8, 7.25), (12.2, 7.25))
    rounded_box(ax, 12.2, 5.25, 3.45, 1.0, "Initialization",
                "owned ranks = 1/N; reduce\ninitial global dangling mass", PURPLE, PURPLE_EDGE)
    arrow(ax, (13.925, 6.75), (13.925, 6.25))

    # Repeated iteration: separate local work occurs while the requests are pending.
    loop = FancyBboxPatch((0.35, 1.45), 12.55, 3.35,
                          boxstyle="round,pad=0.04,rounding_size=0.14",
                          linewidth=1.5, edgecolor=GREEN_EDGE, facecolor="#fbfdfb")
    ax.add_patch(loop)
    ax.text(0.65, 4.66, "Repeated iteration on every rank",
            ha="left", va="center", fontsize=11, weight="bold", color=GREEN_EDGE)

    rounded_box(ax, 0.65, 2.75, 2.35, 1.15, "Post rank exchange",
                "MPI_Irecv / MPI_Isend\nprevious values for ghosts", BLUE, BLUE_EDGE)
    rounded_box(ax, 3.45, 3.42, 2.45, 0.82, "Independent local work",
                "owned-source rank / out-degree\nwhile requests are outstanding", GREEN, GREEN_EDGE, fontsize=9.5)
    rounded_box(ax, 3.45, 2.02, 2.45, 0.74, "Wait for messages",
                "MPI_Waitall", AMBER, AMBER_EDGE)
    rounded_box(ax, 6.15, 2.68, 2.4, 1.28, "Local PageRank update",
                "incoming CSR + ghost values\nbase + dangling share\nlocal L1 error and dangling mass", GREEN, GREEN_EDGE, fontsize=8.2)
    rounded_box(ax, 8.85, 2.75, 1.85, 1.15, "Global reduction",
                "MPI_Allreduce(SUM)\nL1 error + dangling mass", PURPLE, PURPLE_EDGE, fontsize=9.5)
    decision = Polygon([(10.95, 3.38), (11.7, 4.12), (12.45, 3.38), (11.7, 2.64)],
                       closed=True, linewidth=1.5, edgecolor=AMBER_EDGE, facecolor=AMBER)
    ax.add_patch(decision)
    ax.text(11.7, 3.38, "error < tol\nor max iter?", ha="center", va="center",
            fontsize=9.2, color=NAVY)

    # Initial state enters the iteration after the initial dangling-mass reduction.
    ax.plot([12.2, 12.2, 0.48, 0.48], [5.25, 5.02, 5.02, 3.32],
            color=LINE, linewidth=1.4)
    ax.annotate("", xy=(0.65, 3.32), xytext=(0.48, 3.32),
                arrowprops={"arrowstyle": "-|>", "color": LINE, "lw": 1.4})
    ax.text(7.0, 5.04, "initial dangling mass is global before iteration 1",
            ha="center", va="bottom", fontsize=8.2, color=LINE,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})
    arrow(ax, (3.0, 3.35), (3.45, 3.83), color=GREEN_EDGE,
          label="independent work", label_xy=(3.35, 4.2))
    arrow(ax, (4.68, 3.42), (4.68, 2.76), color=GREEN_EDGE)
    arrow(ax, (3.0, 2.95), (3.45, 2.39), color=AMBER_EDGE)
    arrow(ax, (5.9, 2.39), (6.15, 3.0), color=AMBER_EDGE)
    arrow(ax, (8.55, 3.32), (8.85, 3.32))
    arrow(ax, (10.7, 3.32), (10.95, 3.32))
    # Continue loops over the computation nodes, inside the iteration panel.
    ax.plot([11.7, 11.7, 1.82, 1.82], [4.12, 4.48, 4.48, 3.9],
            color=BLUE_EDGE, linewidth=1.3, linestyle="--")
    ax.annotate("", xy=(1.82, 3.9), xytext=(1.82, 4.38),
                arrowprops={"arrowstyle": "-|>", "color": BLUE_EDGE, "lw": 1.3})
    ax.text(7.0, 4.48, "No: continue if tolerance is unmet and iteration limit remains",
            ha="center", va="bottom", fontsize=8.2, color=BLUE_EDGE,
            bbox={"facecolor": "white", "edgecolor": "none", "pad": 1.5})

    # Stop path: aggregate timings/rank sum, gather final blocks, then rank-0 output.
    rounded_box(ax, 13.45, 4.0, 2.2, 1.0, "After loop",
                "MPI_Allreduce timing (MAX)\nand rank sum (SUM)", PURPLE, PURPLE_EDGE, fontsize=9.3)
    rounded_box(ax, 13.45, 2.45, 2.2, 1.0, "Gather final ranks",
                "MPI_Gather counts + MPI_Gatherv\nlocal rank blocks to rank 0", BLUE, BLUE_EDGE, fontsize=9.1)
    rounded_box(ax, 13.45, 0.9, 2.2, 1.0, "Rank 0 output",
                "top-ranked vertices; optional file\noptional Sequential verification", GREEN, GREEN_EDGE, fontsize=9.1)
    arrow(ax, (12.45, 3.38), (13.45, 4.5), color=GREEN_EDGE,
          label="Yes: stop", label_xy=(13.05, 3.9))
    arrow(ax, (14.55, 4.0), (14.55, 3.45), color=PURPLE_EDGE)
    arrow(ax, (14.55, 2.45), (14.55, 1.9), color=BLUE_EDGE)

    ax.text(8, 0.35,
            "The implementation schedules local work before MPI_Waitall; this is an overlap opportunity, not proof that communication is fully hidden.",
            ha="center", va="center", fontsize=9, color="#52616c")
    fig.savefig(PNG_OUT, dpi=200, bbox_inches="tight", facecolor="white")
    fig.savefig(SVG_OUT, bbox_inches="tight", facecolor="white")
    plt.close(fig)
    print(f"Wrote {PNG_OUT} and {SVG_OUT}")


if __name__ == "__main__":
    main()
