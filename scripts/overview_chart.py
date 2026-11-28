"""Draw reports/savings.png: API cost saved by fixing prompt caching, one bar per agent or framework.

Usage: python scripts/overview_chart.py
Reads the per-run tables in reports/*_runs.csv and reports/screen.csv. All bars are Claude
Sonnet 5.5, the same 9 runs with default settings and with caching fixed or switched on.
"""

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
BLUE = "#2a78d6"
INK, MUTED, GRID, SURFACE = "#0b0b0b", "#52514e", "#e4e3df", "#fcfcfb"


def from_runs(label, agent):
    """Cache hit rate (%) and total cost of one agent's runs under one label."""
    runs = [r for r in csv.DictReader(open(ROOT / "reports" / f"{label}_runs.csv")) if r["agent"] == agent]
    prompt = sum(int(r["prompt_tokens"]) for r in runs)
    return 100 * sum(int(r["cache_read"]) for r in runs) / prompt, sum(float(r["cost_usd"]) for r in runs)


def from_screen(framework, setup):
    for r in csv.DictReader(open(ROOT / "reports" / "screen.csv")):
        if (r["framework"], r["model"], r["setup"]) == (framework, "claude-sonnet-5-5", setup):
            return 100 * float(r["cache_hit_rate"]), float(r["cost_usd"])


# name, (hit rate, cost) with defaults, (hit rate, cost) with caching fixed or switched on
items = [
    ("smolagents", from_runs("baseline-sonnet", "smolagents"), from_runs("cache-kwarg-sonnet", "smolagents")),
    ("Cline", from_runs("baseline-sonnet", "cline"), from_runs("pr15340-sonnet", "cline")),
    ("agno", from_runs("baseline-sonnet", "agno"), from_runs("cache-auto-sonnet", "agno")),
    ("Pydantic AI", from_screen("pydantic-ai", "defaults"), from_screen("pydantic-ai", "caching option on")),
    ("LangChain", from_screen("langchain", "defaults"), from_screen("langchain", "caching option on")),
    ("OpenAI Agents SDK", from_screen("openai-agents", "defaults"), from_screen("openai-agents", "caching option on")),
    ("Strands", from_screen("strands", "defaults"), from_screen("strands", "caching option on")),
]
# One number per row: the share of the cost that went away. Largest first.
saved = sorted(((name, 100 * (1 - after[1] / before[1]), before[1], after[1]) for name, before, after in items), key=lambda row: -row[1])

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK})
fig, ax = plt.subplots(figsize=(9, 4.6), facecolor=SURFACE)
ax.set_facecolor(SURFACE)
for i, (name, percent, before, after) in enumerate(saved):
    ax.barh(i, percent, height=0.6, color=BLUE)
    ax.text(percent + 1, i, f"{percent:.0f}%   (US\\${before:.2f} → US\\${after:.2f})", va="center", fontsize=9.5, color=INK)
ax.set_yticks(range(len(saved)), [row[0] for row in saved])
ax.invert_yaxis()
ax.set_xlim(0, 100)
ax.set_xlabel("API cost saved (%)")
ax.grid(axis="x", color=GRID, linewidth=0.8)
ax.set_axisbelow(True)
ax.spines[["top", "right", "bottom"]].set_visible(False)
ax.spines["left"].set_color(GRID)
ax.tick_params(length=0)
ax.set_title("API cost saved by fixing or switching on prompt caching", loc="left", fontsize=12, fontweight="bold")
fig.text(0.01, 0.015, "Claude Sonnet 5.5, the same 9 runs before and after. OpenHands is not shown: it needed no fix.", fontsize=8, color=MUTED)
fig.tight_layout(rect=(0, 0.04, 1, 1))
fig.savefig(ROOT / "reports" / "savings.png", dpi=160)
