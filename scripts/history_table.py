"""Summarise the release-history runs: one row per release, written to reports/history.csv.

Usage: python scripts/history_table.py
Reads logs/<agent>/<prefix>-<version>/<task>-r<n>/ for the three series run by history.py.
Release dates come from the package registries (npm for Cline, PyPI for OpenHands).
"""

import csv
import json
import subprocess
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# (agent, label prefix, model the series ran on)
SERIES = [("cline", "hist", "claude-haiku-5-5"), ("openhands", "hist", "claude-haiku-4-5"), ("openhands", "h55", "claude-haiku-5-5")]


def release_dates(agent):
    if agent == "cline":
        out = subprocess.run("npm view cline time --json", shell=True, capture_output=True, text=True, check=True).stdout
        return {version: stamp[:10] for version, stamp in json.loads(out).items()}
    with urllib.request.urlopen("https://pypi.org/pypi/openhands-sdk/json") as response:
        releases = json.load(response)["releases"]
    return {version: files[0]["upload_time"][:10] for version, files in releases.items() if files}


rows = []
for agent, prefix, model in SERIES:
    dates = release_dates(agent)
    folders = (ROOT / "logs" / agent).glob(f"{prefix}-*")
    for folder in sorted(folders, key=lambda f: [int(part) for part in f.name.split("-")[1].split(".")]):
        version = folder.name.split("-")[1]
        runs = passed = calls = uncached = written = read = output = 0
        cost = input_cost = 0.0
        for run in folder.iterdir():
            runs += 1
            passed += json.loads((run / "result.json").read_text())["passed"]
            for line in (run / "calls.jsonl").read_text().splitlines():
                call = json.loads(line)
                if not call["ok"]:
                    continue
                tokens = call["tokens"]
                calls += 1
                uncached += tokens["input"]
                written += tokens["cache_write"]
                read += tokens["cache_read"]
                output += tokens["output"]
                cost += call["cost_usd"]
        prompt = uncached + written + read
        rows.append({
            "agent": agent,
            "model": model,
            "version": version,
            "released": dates[version],
            "runs": runs,
            "passed": passed,
            "calls": calls,
            "prompt_tokens": prompt,
            "uncached_tokens": uncached,
            "cache_write_tokens": written,
            "cache_read_tokens": read,
            "output_tokens": output,
            "cache_hit_pct": round(100 * read / prompt, 1),
            "cost_usd": round(cost, 4),
            "cost_per_run_usd": round(cost / runs, 4),
            "log_dir": f"logs/{agent}/{folder.name}",
        })

with open(ROOT / "reports" / "history.csv", "w", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=rows[0].keys())
    writer.writeheader()
    writer.writerows(rows)

for row in rows:
    print(f"{row['agent']:9} {row['model']:17} {row['version']:7} {row['released']}  passed {row['passed']}/{row['runs']}  calls {row['calls']:3}  "
          f"prompt {row['prompt_tokens']:8}  out {row['output_tokens']:6}  hit {row['cache_hit_pct']:5}%  ${row['cost_per_run_usd']:.4f}/run")
