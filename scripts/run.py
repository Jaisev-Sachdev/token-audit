"""Run one agent on one task and record the result. The proxy must already be running.

Usage: python scripts/run.py <agent> <task> <label> <repeat number> [model]
  agent: smolagents | openhands | cline | agno
  task:  t1_bugfix | t2_feature | t3_explain
  label: e.g. baseline, or the name of a fix branch
Logs go to logs/<agent>/<label>/<task>-r<repeat>/. Runs must be one at a time,
because the proxy tags calls with the single run named in logs/CURRENT_RUN.
"""

import json
import os
import subprocess
import sys
import time
from pathlib import Path

import tasks

ROOT = tasks.ROOT
PROXY_URL = "http://127.0.0.1:4000"
PROXY_KEY = "sk-local-audit"  # local proxy key, not the Anthropic key
TIMEOUT_SECONDS = 20 * 60
BUN = ROOT / "tools" / "node_modules" / "bun" / "bin" / "bun.exe"
CLINE_DIR = ROOT / "repos" / "cline" / "apps" / "cli"
CLINE_STATE = ROOT / "workdirs" / "_cline_state"
AGENT_REPOS = {
    "smolagents": ROOT / "repos" / "smolagents",
    "openhands": ROOT / "repos" / "software-agent-sdk",
    "cline": ROOT / "repos" / "cline",
}
AGENT_VERSIONS = {"agno": "3.2.1"}  # agents installed from PyPI, not run from a cloned repo

agent, task, label, repeat = sys.argv[1:5]
model = sys.argv[5] if len(sys.argv) > 5 else "claude-haiku-5-5"

run_name = f"{agent}/{label}/{task}-r{repeat}"
log_dir = ROOT / "logs" / run_name
workdir = ROOT / "workdirs" / run_name.replace("/", "-")
if log_dir.exists():
    sys.exit(f"{log_dir} already exists; pick a new label or repeat number")
log_dir.mkdir(parents=True)
tasks.make_workdir(task, workdir)
prompt_file = log_dir / "prompt.txt"
prompt_file.write_text(tasks.PROMPTS[task] + tasks.PROMPT_SUFFIX, encoding="utf-8")

env = dict(os.environ, PYTHONUTF8="1", PYTHONPATH="src", AUDIT_MODEL=model, AUDIT_LABEL=label, AUDIT_PROXY_URL=PROXY_URL, AUDIT_PROXY_KEY=PROXY_KEY)
env.pop("ANTHROPIC_API_KEY", None)  # agents must only ever see the local proxy key

if agent == "smolagents":
    cmd = [str(ROOT / ".venv-smol" / "Scripts" / "python.exe"), str(ROOT / "agents" / "run_smolagents.py"), str(prompt_file)]
elif agent.startswith("screen-"):
    # Several frameworks share one runner and one environment; see agents/run_screen.py.
    env["AUDIT_AGENT"] = agent
    cmd = [str(ROOT / ".venv-screen" / "Scripts" / "python.exe"), str(ROOT / "agents" / "run_screen.py"), str(prompt_file)]
elif agent == "agno":
    cmd = [str(ROOT / ".venv-agno" / "Scripts" / "python.exe"), str(ROOT / "agents" / "run_agno.py"), str(prompt_file)]
elif agent == "openhands":
    # AUDIT_OH_PYTHON points at an environment holding a specific published release (see history.py).
    python = os.environ.get("AUDIT_OH_PYTHON", str(ROOT / ".venv-oh" / "Scripts" / "python.exe"))
    cmd = [python, str(ROOT / "agents" / "run_openhands.py"), str(prompt_file)]
elif agent == "cline":
    env["CLINE_BUILD_ENV"] = "development"
    cline = [str(BUN), "--conditions=development", str(CLINE_DIR / "src" / "index.ts")]
    if "AUDIT_CLINE_BIN" in os.environ:
        # A specific published release installed from npm (see history.py), with its own settings folder.
        cline = ["node", os.environ["AUDIT_CLINE_BIN"]]
        CLINE_STATE = ROOT / "workdirs" / f"_cline_state_{label}"
    state = ["--config", str(CLINE_STATE / "config"), "--data-dir", str(CLINE_STATE / "data")]
    subprocess.run(cline + ["auth", "--provider", "anthropic", "--apikey", PROXY_KEY, "--modelid", model] + state, env=env, check=True)
    # The auth command refuses --baseurl for Anthropic, but the saved provider settings accept a baseUrl field.
    settings_file = CLINE_STATE / "data" / "settings" / "providers.json"
    settings = json.loads(settings_file.read_text())
    settings["providers"]["anthropic"]["settings"]["baseUrl"] = PROXY_URL + "/v1"
    settings_file.write_text(json.dumps(settings, indent=2))
    cmd = cline + ["--json", "-P", "anthropic", "-m", model, "-c", str(workdir)] + state + [prompt_file.read_text(encoding="utf-8")]
else:
    sys.exit(f"unknown agent {agent}")

(ROOT / "logs" / "CURRENT_RUN").write_text(run_name)
started = time.time()
timed_out = False
with open(log_dir / "agent.out", "w", encoding="utf-8") as out:
    try:
        exit_code = subprocess.run(cmd, cwd=workdir, env=env, stdin=subprocess.DEVNULL, stdout=out, stderr=subprocess.STDOUT, timeout=TIMEOUT_SECONDS).returncode
    except subprocess.TimeoutExpired:
        exit_code, timed_out = None, True
(ROOT / "logs" / "CURRENT_RUN").unlink()

result = {
    "run": run_name,
    "model": model,
    "passed": tasks.check(task, workdir),
    "exit_code": exit_code,
    "timed_out": timed_out,
    "seconds": round(time.time() - started, 1),
    "agent_version": os.environ.get("AUDIT_AGENT_VERSION", AGENT_VERSIONS.get(agent, "source")),
    "agent_commit": subprocess.run(["git", "rev-parse", "HEAD"], cwd=AGENT_REPOS[agent], capture_output=True, text=True).stdout.strip() if agent in AGENT_REPOS else "",
}
(log_dir / "result.json").write_text(json.dumps(result, indent=2))
print(json.dumps(result))
