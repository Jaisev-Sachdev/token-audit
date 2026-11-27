"""Summarise logged runs into one CSV row per run and print a per-agent table.

Usage: python scripts/summarize.py <label>      e.g. baseline
Reads logs/<agent>/<label>/<task>-r<n>/calls.jsonl and result.json.
Writes reports/<label>_runs.csv. Every number comes straight from those logs.
"""

import csv
import json
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
label = sys.argv[1]

rows = []
for run_dir in sorted((ROOT / "logs").glob(f"*/{label}/*-r*")):
    result_file = run_dir / "result.json"
    calls_file = run_dir / "calls.jsonl"
    if not result_file.exists():
        continue  # run still in progress or crashed before finishing
    result = json.loads(result_file.read_text())
    calls = [json.loads(line) for line in calls_file.read_text().splitlines()] if calls_file.exists() else []
    ok_calls = [call for call in calls if call["ok"]]
    total = {kind: sum(call["tokens"][kind] for call in ok_calls) for kind in ("input", "cache_write", "cache_read", "output")}
    prompt_tokens = total["input"] + total["cache_write"] + total["cache_read"]
    rows.append({
        "agent": run_dir.parts[-3],
        "task": run_dir.name.rsplit("-r", 1)[0],
        "repeat": run_dir.name.rsplit("-r", 1)[1],
        "passed": result["passed"],
        "timed_out": result["timed_out"],
        "calls": len(ok_calls),
        "failed_calls": len(calls) - len(ok_calls),
        "uncached_input": total["input"],
        "cache_write": total["cache_write"],
        "cache_read": total["cache_read"],
        "prompt_tokens": prompt_tokens,
        "output": total["output"],
        "cache_hit_rate": round(total["cache_read"] / prompt_tokens, 4) if prompt_tokens else 0,
        "cost_usd": round(sum(call["cost_usd"] or 0 for call in ok_calls), 6),
        "seconds": result["seconds"],
        "log": str(calls_file.relative_to(ROOT)).replace("\\", "/"),
    })

if not rows:
    sys.exit(f"no finished runs with label {label}")

out_file = ROOT / "reports" / f"{label}_runs.csv"
with open(out_file, "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=list(rows[0]))
    writer.writeheader()
    writer.writerows(rows)

print(f"{'agent':11}{'task':12}{'runs':>5}{'pass':>5}{'calls':>7}{'prompt tok':>12}{'min':>10}{'max':>10}{'hit rate':>9}{'cost $':>9}")
groups = sorted({(row["agent"], row["task"]) for row in rows})
for agent, task in groups:
    group = [row for row in rows if (row["agent"], row["task"]) == (agent, task)]
    prompt = [row["prompt_tokens"] for row in group]
    print(
        f"{agent:11}{task:12}{len(group):>5}{sum(row['passed'] for row in group):>5}"
        f"{statistics.median(row['calls'] for row in group):>7.0f}{statistics.median(prompt):>12.0f}"
        f"{min(prompt):>10}{max(prompt):>10}"
        f"{statistics.median(row['cache_hit_rate'] for row in group):>9.1%}"
        f"{statistics.median(row['cost_usd'] for row in group):>9.4f}"
    )
print(f"\ncalls, prompt tok, hit rate and cost are medians per run. Total cost of these runs: ${sum(row['cost_usd'] for row in rows):.4f}")
print(f"Wrote {out_file.relative_to(ROOT)}")
