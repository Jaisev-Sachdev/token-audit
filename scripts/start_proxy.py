"""Start the LiteLLM proxy on 127.0.0.1:4000 with keys loaded from .env.

Usage: python scripts/start_proxy.py [config file inside proxy/, default config.yaml]
The key values are passed to the proxy process only; nothing here prints them.
"""

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

env = dict(os.environ, PYTHONUTF8="1")
for line in (ROOT / ".env").read_text().splitlines():
    if "=" in line and not line.startswith("#"):
        name, value = line.split("=", 1)
        env[name.strip()] = value.strip()

config = sys.argv[1] if len(sys.argv) > 1 else "config.yaml"
litellm = ROOT / ".venv" / "Scripts" / "litellm.exe"
subprocess.run([str(litellm), "--config", config, "--host", "127.0.0.1", "--port", "4000"], cwd=ROOT / "proxy", env=env)
