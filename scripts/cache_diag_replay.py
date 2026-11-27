"""Replay the first calls of a logged run to Anthropic with its cache diagnostics beta switched on.

Usage: python scripts/cache_diag_replay.py <log folder of one run> [number of calls, default 3]
Question being tested: does Anthropic's own diagnostics explain the cache miss we found by hand?
Goes straight to Anthropic (not through the proxy), so its small cost is printed here and is
not in logs/spend.json. The key is read from .env and never printed.
"""

import json
import sys
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
run_dir = Path(sys.argv[1])
how_many = int(sys.argv[2]) if len(sys.argv) > 2 else 3

key = next(line.split("=", 1)[1].strip() for line in (ROOT / ".env").read_text().splitlines() if line.startswith("ANTHROPIC_API_KEY="))
headers = {
    "x-api-key": key,
    "anthropic-version": "2023-06-01",
    "anthropic-beta": "cache-diagnosis-2026-04-07",
    "content-type": "application/json",
}

calls = [json.loads(line) for line in (run_dir / "calls.jsonl").read_text().splitlines()]
previous_id = None
results = []
for call in calls[:how_many]:
    body = json.loads((run_dir / "requests" / f"{call['call_id']}.json").read_text())
    body["stream"] = False
    body["max_tokens"] = 1024  # we only care about the prompt side
    body["diagnostics"] = {"previous_message_id": previous_id}
    response = httpx.post("https://api.anthropic.com/v1/messages", headers=headers, json=body, timeout=120)
    data = response.json()
    if response.status_code != 200:
        print("HTTP", response.status_code, json.dumps(data)[:600])
        break
    previous_id = data["id"]
    results.append({"usage": data["usage"], "diagnostics": data.get("diagnostics")})
    print(json.dumps(results[-1], indent=2))

out_dir = ROOT / "reports" / "competitors"
out_dir.mkdir(exist_ok=True)
out_file = out_dir / f"anthropic_cache_diagnostics_{run_dir.parent.parent.name}_{run_dir.name}.json"
out_file.write_text(json.dumps(results, indent=2))
print("saved", out_file.relative_to(ROOT))
