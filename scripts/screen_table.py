"""Summarise the framework comparison: one row per framework, model and setup.

Usage: python scripts/screen_table.py
Reads logs/screen-<framework>/<label>/<task>-r<n>/ and writes reports/screen.csv.
Every number comes straight from those logs, priced with proxy/prices.json.
"""

import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PRICES = json.loads((ROOT / "proxy" / "prices.json").read_text())
LABELS = {
    "baseline": ("claude-haiku-5-5", "defaults"),
    "cache-on": ("claude-haiku-5-5", "caching option on"),
    "baseline-sonnet": ("claude-sonnet-5-5", "defaults"),
    "cache-on-sonnet": ("claude-sonnet-5-5", "caching option on"),
}

rows = []
for agent_dir in sorted((ROOT / "logs").glob("screen-*")):
    for label, (model, setup) in LABELS.items():
        price = PRICES[model]["standard"]
        runs = passed = calls = 0
        tokens = {"input": 0, "cache_write": 0, "cache_read": 0, "output": 0}
        cost = 0.0
        for run_dir in sorted((agent_dir / label).glob("*-r*")):
            if not (run_dir / "result.json").exists():
                continue  # run still in progress or crashed before finishing
            runs += 1
            passed += json.loads((run_dir / "result.json").read_text())["passed"]
            for line in (run_dir / "calls.jsonl").read_text().splitlines():
                call = json.loads(line)
                if not call["ok"]:
                    continue
                calls += 1
                cost += call["cost_usd"]
                for kind in tokens:
                    tokens[kind] += call["tokens"][kind]
                # The per-million price below assumes standard pricing for every call.
                assert sum(call["tokens"][k] for k in ("input", "cache_write", "cache_read")) < 100000
        if not runs:
            continue
        prompt = tokens["input"] + tokens["cache_write"] + tokens["cache_read"]
        input_cost = sum(tokens[kind] * price[kind] for kind in ("input", "cache_write", "cache_read")) / 1e6
        rows.append({
            "framework": agent_dir.name.removeprefix("screen-"),
            "model": model,
            "setup": setup,
            "runs": runs,
            "passed": passed,
            "calls": calls,
            "prompt_tokens": prompt,
            "cache_hit_rate": round(tokens["cache_read"] / prompt, 4),
            "cost_usd": round(cost, 4),
            "usd_per_mtok_prompt": round(input_cost / prompt * 1e6, 4),
            "logs": f"logs/{agent_dir.name}/{label}/",
        })

with open(ROOT / "reports" / "screen.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

for row in rows:
    print(" | ".join(str(value) for value in row.values()))
