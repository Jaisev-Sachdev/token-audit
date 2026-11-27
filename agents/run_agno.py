"""Run one task with an agno Agent using agno's own shell and file tools.

Usage: python run_agno.py <prompt file>   (run from the task's working directory)
The label picks the caching setup:
  baseline...     agno defaults (no caching options)
  cache-flags...  agno's own options: cache_system_prompt and cache_tools
  cache-auto...   the same, plus Anthropic's automatic caching passed through request_params
"""

import os
import sys
from pathlib import Path

from agno.agent import Agent
from agno.models.anthropic import Claude
from agno.tools.file import FileTools
from agno.tools.shell import ShellTools

label = os.environ["AUDIT_LABEL"]
options = {}
if label.startswith("cache-flags") or label.startswith("cache-auto"):
    options["cache_system_prompt"] = True
    options["cache_tools"] = True
if label.startswith("cache-auto"):
    # No agno change: request_params are forwarded to the Anthropic request, and a top-level
    # cache_control asks Anthropic to cache up to the newest message on every call.
    options["request_params"] = {"cache_control": {"type": "ephemeral"}}

model = Claude(
    id=os.environ["AUDIT_MODEL"],
    api_key=os.environ["AUDIT_PROXY_KEY"],
    client_params={"base_url": os.environ["AUDIT_PROXY_URL"]},
    **options,
)
workdir = Path.cwd()
agent = Agent(model=model, tools=[ShellTools(base_dir=workdir), FileTools(base_dir=workdir)])
agent.print_response(Path(sys.argv[1]).read_text(encoding="utf-8"))
