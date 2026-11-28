"""Draw reports/hit_rate.png and reports/cost.png: every agent and framework, before and after.

Usage: python scripts/overview_chart.py
Reads the per-run tables in reports/*_runs.csv and reports/screen.csv. All rows are Claude
Sonnet 5.5 except OpenHands, which was only run on Haiku 5.5 and so appears in the hit-rate
chart only.
"""

import csv
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parent.parent
BLUE, ORANGE = "#2a78d6", "#eb6834"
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
openhands = ("OpenHands\n(Haiku 5.5)", from_runs("baseline", "openhands"), None)

plt.rcParams.update({"font.family": "Segoe UI", "font.size": 10, "text.color": INK, "axes.labelcolor": MUTED, "xtick.color": MUTED, "ytick.color": INK})


def chart(rows, column, title, xlabel, xmax, fmt, file_name, note):
    fig, ax = plt.subplots(figsize=(9, 0.62 * len(rows) + 1.6), facecolor=SURFACE)
    ax.set_facecolor(SURFACE)
    for i, (name, before, after) in enumerate(rows):
        for offset, values, colour in ((-0.19, before, ORANGE), (0.19, after, BLUE)):
            if values is None:
                continue
            value = values[column]
            # A zero-length bar is invisible, so a zero gets a thin stub and says what it means.
            ax.barh(i + offset, max(value, xmax * 0.004), height=0.34, color=colour)
            label = fmt(value) if value else fmt(value) + " (nothing read from cache)"
            ax.text(value + xmax * 0.012, i + offset, label, va="center", fontsize=9, color=INK)
        if after is not None and column == 1:
            ax.text(xmax, i, f"−{100 * (1 - after[1] / before[1]):.0f}%", va="center", ha="right", fontsize=11, fontweight="bold", color=INK)
    ax.set_yticks(range(len(rows)), [r[0] for r in rows])
    ax.invert_yaxis()
    ax.set_xlim(0, xmax)
    ax.set_xlabel(xlabel)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)
    ax.spines[["top", "right", "bottom"]].set_visible(False)
    ax.spines["left"].set_color(GRID)
    ax.tick_params(length=0)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", pad=26)
    handles = [plt.Rectangle((0, 0), 1, 1, color=ORANGE), plt.Rectangle((0, 0), 1, 1, color=BLUE)]
    ax.legend(handles, ["Default settings", "Caching fixed or switched on"], loc="lower left", bbox_to_anchor=(0, 1.0), ncol=2, frameon=False, fontsize=9, handlelength=1.2, borderaxespad=0.2)
    fig.text(0.01, 0.015, note, fontsize=8, color=MUTED)
    fig.tight_layout(rect=(0, 0.04, 1, 1))
    fig.savefig(ROOT / "reports" / file_name, dpi=160)


chart(
    items + [openhands], 0, "Share of prompt tokens read from cache", "Cache hit rate (%)", 100, lambda v: f"{v:.1f}%", "hit_rate.png",
    "Claude Sonnet 5.5, 9 runs per bar. OpenHands was run on Haiku 5.5 only and needed no fix.",
)
chart(
    items, 1, "API cost of the same 9 runs", "US$ for 9 runs", 3.4, lambda v: f"${v:.2f}", "cost.png",
    "Claude Sonnet 5.5, three coding tasks × 3 repeats. Logged token counts × list prices.",
)
