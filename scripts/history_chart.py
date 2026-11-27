"""Draw reports/history.png from reports/history.csv (written by history_table.py).

Usage: python scripts/history_chart.py
Three panels over release date: cache hit rate for all three series, then cost per run for
Cline and for OpenHands separately, because the two ran on different models and prices.
"""

import csv
from datetime import date
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"

rows = list(csv.DictReader(open(ROOT / "reports" / "history.csv")))


def series(agent, model, column):
    points = [(date.fromisoformat(r["released"]), float(r[column]), r["version"]) for r in rows if r["agent"] == agent and r["model"] == model]
    return [p[0] for p in points], [p[1] for p in points], [p[2] for p in points]


plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": MUTED})
fig, (hit, cline_cost, oh_cost) = plt.subplots(3, 1, figsize=(9, 9.5), sharex=True, facecolor=SURFACE, gridspec_kw={"height_ratios": [1.5, 1, 1]})
for panel in (hit, cline_cost, oh_cost):
    panel.set_facecolor(SURFACE)
    panel.grid(axis="y", color=GRID, linewidth=0.8)
    panel.set_axisbelow(True)
    panel.spines[["top", "right", "left"]].set_visible(False)
    panel.spines["bottom"].set_color(GRID)
    panel.tick_params(length=0)

# Panel 1: cache hit rate
for agent, model, colour, label in [
    ("openhands", "claude-haiku-4-5", BLUE, "OpenHands on Haiku 4.5"),
    ("openhands", "claude-haiku-5-5", AQUA, "OpenHands on Haiku 5.5\n(bug-fix task only, 1 run each)"),
    ("cline", "claude-haiku-5-5", ORANGE, "Cline on Haiku 5.5"),
]:
    x, y, _ = series(agent, model, "cache_hit_pct")
    hit.plot(x, y, color=colour, linewidth=2, marker="o", markersize=5, markeredgecolor=SURFACE, markeredgewidth=1)
    hit.annotate(label, (x[-1], y[-1]), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9, color=INK)
hit.set_ylim(0, 100)
hit.set_ylabel("Cache hit rate (%)")
hit.set_title("Share of prompt tokens read from cache, by release", loc="left", fontsize=12, fontweight="bold")

# Panel 2: Cline cost per run
x, y, versions = series("cline", "claude-haiku-5-5", "cost_per_run_usd")
cline_cost.plot(x, y, color=ORANGE, linewidth=2, marker="o", markersize=5, markeredgecolor=SURFACE, markeredgewidth=1)
for xi, yi, version in zip(x, y, versions):
    if version in ("3.0.18", "3.0.75"):
        cline_cost.annotate(f"{version}: ${yi:.4f}", (xi, yi), xytext=(8, 6), textcoords="offset points", fontsize=9)
cline_cost.set_ylim(0, 0.03)
cline_cost.set_ylabel("US$ per run")
cline_cost.set_title("Cline: cost per run (Haiku 5.5, 6 runs per release)", loc="left", fontsize=12, fontweight="bold")

# Panel 3: OpenHands cost per run
x, y, _ = series("openhands", "claude-haiku-4-5", "cost_per_run_usd")
oh_cost.plot(x, y, color=BLUE, linewidth=2, marker="o", markersize=5, markeredgecolor=SURFACE, markeredgewidth=1)
oh_cost.set_ylim(0, 0.18)
oh_cost.set_ylabel("US$ per run")
oh_cost.set_xlabel("Release date (2026)")
oh_cost.set_title("OpenHands: cost per run (Haiku 4.5, 3 runs per release)", loc="left", fontsize=12, fontweight="bold")
oh_cost.xaxis.set_major_formatter(matplotlib.dates.DateFormatter("%d %b"))

fig.subplots_adjust(left=0.09, right=0.74, top=0.95, bottom=0.07, hspace=0.28)
fig.savefig(ROOT / "reports" / "history.png", dpi=160)
