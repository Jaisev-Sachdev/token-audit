"""Compare two labels for one agent, task by task, using the per-run CSVs from summarize.py.

Usage: python scripts/compare.py <agent> <before label> <after label>
Prints medians and the min-max range per task. Caching does not reduce how many tokens are
sent, it reduces what they cost, so cost per run is the headline. Cost comes from the
logged token counts priced with proxy/prices.json.
"""

import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
agent, before, after = sys.argv[1:4]


def load(label: str) -> list[dict]:
    with open(ROOT / "reports" / f"{label}_runs.csv") as f:
        return [row for row in csv.DictReader(f) if row["agent"] == agent]


def spread(values: list[float]) -> str:
    return f"{statistics.median(values):.4f} ({min(values):.4f}-{max(values):.4f})"


print(f"{agent}: {before} -> {after}")
print(f"{'task':12}{'runs':>6}{'pass':>6}{'calls':>7}{'hit rate':>10}   cost per run $, median (min-max)")
for task in ("t1_bugfix", "t2_feature", "t3_explain"):
    medians = {}
    for label in (before, after):
        runs = [row for row in load(label) if row["task"] == task]
        costs = [float(row["cost_usd"]) for row in runs]
        medians[label] = statistics.median(costs)
        print(
            f"{task:12}{len(runs):>6}{sum(row['passed'] == 'True' for row in runs):>6}"
            f"{statistics.median(int(row['calls']) for row in runs):>7.0f}"
            f"{statistics.median(float(row['cache_hit_rate']) for row in runs):>10.1%}   {spread(costs)}  [{label}]"
        )
    change = (medians[after] - medians[before]) / medians[before]
    print(f"{'':12}median cost change: {change:+.1%}\n")

totals = {label: sum(float(row["cost_usd"]) for row in load(label)) for label in (before, after)}
print(f"All runs: ${totals[before]:.4f} -> ${totals[after]:.4f} ({(totals[after] - totals[before]) / totals[before]:+.1%})")
