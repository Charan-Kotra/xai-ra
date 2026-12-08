"""Draw the KLM prediction figure used in the report.

Usage:
    python analysis/klm.py --json analysis/output/klm.json
    python analysis/klm_figure.py --klm analysis/output/klm.json --out report/figures/klm.pdf
"""

import argparse
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

INK = "#1F2430"
MUTED = "#6B7280"
GRID = "#E5E7EB"
NEUTRAL = "#A3AAB8"
ACCENT = "#C8590F"


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--klm", default="analysis/output/klm.json")
    parser.add_argument("--out", default="report/figures/klm.pdf")
    args = parser.parse_args()

    per_task = json.loads(Path(args.klm).read_text())["per_task_s"]
    rows = [
        ("A: read quoted source only", per_task["A (quote only, every claim)"], NEUTRAL),
        ("A: find each passage in PDF", per_task["A (find every claim in PDF)"], NEUTRAL),
        ("B: check every claim", per_task["B (check every claim)"], NEUTRAL),
        ("C: check every claim", per_task["C (check every claim)"], NEUTRAL),
        ("C: check flagged claims only", per_task["C (check flagged only)"], ACCENT),
    ]

    plt.rcParams.update({"font.family": "serif", "font.size": 8})
    fig, ax = plt.subplots(figsize=(3.4, 1.85))
    y = list(range(len(rows)))[::-1]
    for yi, (label, val, color) in zip(y, rows):
        ax.barh(yi, val, height=0.62, color=color, edgecolor="white", linewidth=1)
        ax.text(val + 5, yi, f"{val:.0f} s", va="center", ha="left", color=INK, fontsize=7.5)
    ax.set_yticks(y, [r[0] for r in rows], color=INK)
    ax.set_xlim(0, 340)
    ax.set_xlabel("Predicted seconds per task (8 claims)", color=MUTED)
    ax.tick_params(axis="x", colors=MUTED, length=0)
    ax.tick_params(axis="y", length=0)
    ax.xaxis.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for side in ["top", "right", "left"]:
        ax.spines[side].set_visible(False)
    ax.spines["bottom"].set_color(GRID)
    fig.tight_layout(pad=0.3)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(args.out)
    fig.savefig(Path(args.out).with_suffix(".png"), dpi=220)
    print("wrote", args.out)


if __name__ == "__main__":
    main()
