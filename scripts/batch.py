"""Run every agent on every task several times, one run at a time.

Usage: python scripts/batch.py <label> <repeats> [agent ...]
Starts the proxy if it is not already up, skips runs whose log folder already exists
(so an interrupted batch can be resumed), and stops the proxy it started at the end.
"""

import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PYTHON = ROOT / ".venv" / "Scripts" / "python.exe"
TASKS = os.environ.get("BATCH_TASKS", "t1_bugfix,t2_feature,t3_explain").split(",")  # set BATCH_TASKS to run other tasks
HEALTH_URL = "http://127.0.0.1:4000/health/liveliness"
MODEL = os.environ.get("BATCH_MODEL", "claude-haiku-5-5")  # set BATCH_MODEL to run on another model

label, repeats = sys.argv[1], int(sys.argv[2])
agents = sys.argv[3:] or ["smolagents", "openhands", "cline"]


def proxy_is_up() -> bool:
    try:
        return urllib.request.urlopen(HEALTH_URL, timeout=2).status == 200
    except OSError:
        return False


proxy = None
if not proxy_is_up():
    log = open(ROOT / "logs" / "proxy.out", "a")
    proxy = subprocess.Popen([str(PYTHON), str(ROOT / "scripts" / "start_proxy.py")], stdout=log, stderr=log)
    while not proxy_is_up():
        time.sleep(1)

for repeat in range(1, repeats + 1):
    for task in TASKS:
        for agent in agents:
            if (ROOT / "logs" / agent / label / f"{task}-r{repeat}").exists():
                continue
            subprocess.run([str(PYTHON), str(ROOT / "scripts" / "run.py"), agent, task, label, str(repeat), MODEL], stdin=subprocess.DEVNULL)

if proxy:
    subprocess.run(["taskkill", "/F", "/T", "/PID", str(proxy.pid)], capture_output=True)
