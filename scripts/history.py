"""Run the three short tasks against a series of published releases of one agent.

Usage: python scripts/history.py <cline|openhands> <repeats> <version> [<version> ...]
Each release is installed from its package registry (npm for Cline, PyPI for OpenHands), then
run through batch.py with the label hist-<version>. The model and tasks are the same for every
release, so differences between releases come from the agent itself.
"""

import json
import os
import subprocess
import sys
import urllib.request
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
agent, repeats, versions = sys.argv[1], sys.argv[2], sys.argv[3:]
PREFIX = os.environ.get("HIST_PREFIX", "hist")  # label prefix, so runs on different models stay separate
OH_ENV = ROOT / ".venv-oh-hist"
OH_PYTHON = OH_ENV / "Scripts" / "python.exe"

for version in versions:
    env = dict(os.environ, AUDIT_AGENT_VERSION=version)
    if agent == "cline":
        prefix = ROOT / "tools" / "cline" / version
        if not (prefix / "node_modules" / "cline").exists():
            prefix.mkdir(parents=True, exist_ok=True)
            subprocess.run(f'npm install --prefix "{prefix}" --no-fund --no-audit cline@{version}', shell=True, check=True, stdout=subprocess.DEVNULL)
        env["AUDIT_CLINE_BIN"] = str(prefix / "node_modules" / "cline" / "bin" / "cline")
    elif agent == "openhands":
        if not OH_PYTHON.exists():
            subprocess.run([sys.executable, "-m", "venv", str(OH_ENV)], check=True)
        # Install with uv (pip cannot resolve the old pins) and only allow dependency versions that
        # existed up to three days after this release, so each release runs with the libraries of its time.
        with urllib.request.urlopen(f"https://pypi.org/pypi/openhands-sdk/{version}/json") as response:
            released = json.load(response)["urls"][0]["upload_time"][:10]
        cutoff = (date.fromisoformat(released) + timedelta(days=3)).isoformat()
        packages = [f"openhands-sdk=={version}", f"openhands-tools=={version}"]
        uv = str(ROOT / ".venv" / "Scripts" / "uv.exe")
        subprocess.run([uv, "pip", "install", "--quiet", "--python", str(OH_PYTHON), "--exclude-newer", cutoff, *packages], check=True)
        env["AUDIT_OH_PYTHON"] = str(OH_PYTHON)
    else:
        sys.exit(f"unknown agent {agent}")
    print(f"=== {agent} {version}", flush=True)
    subprocess.run([sys.executable, str(ROOT / "scripts" / "batch.py"), f"{PREFIX}-{version}", repeats, agent], env=env, stdin=subprocess.DEVNULL)
